#!/usr/bin/env python3
"""인터뷰 결과(profile.json)로 대상 저장소에 문서·hook·스크립트를 만든다.

모델이 문서를 즉석에서 쓰지 않고 이 스크립트가 템플릿을 찍어내므로 같은 답변이면 같은
결과가 나온다. 다시 실행해도 안전하다.

파일 종류(modules.json의 kind):
- seed     : 없을 때만 만든다. 이후는 사람이 소유한다.
- managed  : `<!-- harness:begin X -->` ~ `<!-- harness:end X -->` 구간만 갱신하고 나머지는 보존한다.
- tool     : 스크립트·hook. 하네스가 마지막으로 쓴 그대로일 때만 새 버전으로 바꾼다
             (사람이 고쳤으면 건너뛰고 알린다. --force-tools로 덮어쓴다).
- lines    : `.gitignore`처럼 줄 단위 파일. 없는 줄만 끝에 덧붙이고 기존 줄은 건드리지 않는다.
- symlink  : 링크. 만들 수 없으면 디렉터리를 복사한다.

사용법:
    python3 render.py --profile profile.json --target DIR [--dry-run] [--force-tools]
    python3 render.py --explain-preset service      # 프리셋의 모듈과 파일 목록
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATES = SKILL_DIR / "templates"
REGISTRY = json.loads((SKILL_DIR / "modules.json").read_text(encoding="utf-8"))
HARNESS_VERSION = "0.1.0"

IF_RE = re.compile(
    r"\{\{#if ([!\w.-]+)\}\}((?:(?!\{\{#if ).)*?)(?:\{\{else\}\}((?:(?!\{\{#if ).)*?))?\{\{/if\}\}",
    re.S,
)
VAR_RE = re.compile(r"\{\{(\w+)\}\}")
REGION_RE = re.compile(
    r"<!-- harness:begin ([\w-]+) -->\n(.*?)<!-- harness:end \1 -->", re.S
)


# ---------------------------------------------------------------------------
# 프로필 해석
# ---------------------------------------------------------------------------


def resolve_modules(profile: dict) -> list[str]:
    presets = REGISTRY["presets"]
    preset = profile.get("preset", "small")
    if preset not in presets:
        raise SystemExit(f"알 수 없는 프리셋: {preset} (가능: {', '.join(presets)})")
    chosen = set(presets[preset]) | set(profile.get("add", []))
    chosen -= set(profile.get("remove", []))
    chosen |= set(REGISTRY["always"])
    unknown = chosen - set(REGISTRY["modules"])
    if unknown:
        raise SystemExit(f"알 수 없는 모듈: {', '.join(sorted(unknown))}")
    # requires 폐포
    changed = True
    while changed:
        changed = False
        for name in list(chosen):
            for dep in REGISTRY["modules"][name].get("requires", []):
                if dep not in chosen:
                    chosen.add(dep)
                    changed = True
    doc_count = len(chosen & set(REGISTRY["doc_modules"]))
    if doc_count >= REGISTRY["doc_lint_threshold"] and "doc-lint" not in profile.get(
        "remove", []
    ):
        chosen.add("doc-lint")
    order = list(REGISTRY["modules"])
    return sorted(chosen, key=order.index)


def fill_from_detection(profile: dict, target: Path) -> dict:
    """프로필에 없는 스택·검사 그룹·CI 설치 명령을 저장소 감지 결과로 채운다."""
    keys = ("stack", "verify_groups", "ci_setup", "node_dirs")
    if all(key in profile for key in keys):
        return profile
    sys.path.insert(0, str(Path(__file__).parent))
    from detect import detect

    found = detect(target)
    return {**{key: found[key] for key in keys}, **profile}


def build_flags(profile: dict, modules: list[str]) -> dict:
    # 모듈 이름이 곧 플래그다(예: {{#if github}}는 github 모듈이 켜졌을 때).
    flags = dict.fromkeys(modules, True)
    for key in ("public", "design_api", "design_data", "product_flows"):
        flags[key] = bool(profile.get(key))
    for name in profile.get("stack", []):
        flags[f"stack.{name}"] = True
    flags["node_ci"] = bool(profile.get("node_dirs"))
    return flags


# ---------------------------------------------------------------------------
# 템플릿
# ---------------------------------------------------------------------------


def render_text(text: str, flags: dict, variables: dict) -> str:
    def truthy(expr: str) -> bool:
        negate = expr.startswith("!")
        value = bool(flags.get(expr.lstrip("!")))
        return not value if negate else value

    while True:
        new = IF_RE.sub(
            lambda m: m.group(2) if truthy(m.group(1)) else (m.group(3) or ""), text
        )
        if new == text:
            break
        text = new

    def var(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in variables:
            raise KeyError(f"템플릿 변수 없음: {key}")
        return str(variables[key])

    return VAR_RE.sub(var, text)


def md_table(header: tuple[str, str], rows: list[tuple[str, str]]) -> str:
    lines = [f"| {header[0]} | {header[1]} |", "| --- | --- |"]
    lines += [f"| {a} | {b} |" for a, b in rows]
    return "\n".join(lines)


def doc_rows(modules: list[str], flags: dict) -> list[tuple[str, str]]:
    rows = []
    for name in modules:
        for row in REGISTRY["modules"][name].get("doc_rows", []):
            question, path, *cond = row
            if cond and not flags.get(cond[0]):
                continue
            label = path.rstrip("/").split("/")[-1] + (
                "/" if path.endswith("/") else ""
            )
            rows.append((question, f"[{label}]({path})"))
    return rows


def change_rows(modules: list[str], flags: dict) -> list[tuple[str, str]]:
    rows = []
    for name in modules:
        for change, docs in REGISTRY["modules"][name].get("change_rows", []):
            rows.append((change, render_text(docs, flags, {})))
    return rows


def bullets(items: list[str], placeholder: str) -> str:
    return "\n".join(f"- {item}" for item in items) if items else f"- {placeholder}"


def toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def verify_toml(profile: dict, modules: list[str]) -> str:
    groups = list(profile.get("verify_groups", []))
    if "doc-lint" in modules and not any(g["name"] == "docs" for g in groups):
        groups.append(
            {
                "name": "docs",
                "paths": ["**/*.md"],
                "commands": ["{python} scripts/check_docs.py"],
                "requires": [],
            }
        )
    out = [
        "# scripts/verify.py가 읽는 검사 그룹. CI(.github/workflows/checks.yml)도 같은 파일을 쓴다.",
        "# paths는 GitHub Actions paths 필터와 같은 glob(`*`, `**`)이다. {python}은 실행 중인 Python으로 바뀐다.",
        "# requires의 도구가 없으면 그 그룹은 건너뛴다(CI에서 --strict면 실패).",
        "",
    ]
    if not groups:
        out += [
            "# 아직 검사 그룹이 없다. 예:",
            "# [[group]]",
            '# name = "python"',
            '# paths = ["**/*.py"]',
            '# commands = ["{python} -m pytest -q"]',
            "",
        ]
    for group in groups:
        out.append("[[group]]")
        out.append(f"name = {toml_str(group['name'])}")
        out.append("paths = [" + ", ".join(toml_str(p) for p in group["paths"]) + "]")
        out.append("commands = [")
        out += [f"  {toml_str(c)}," for c in group["commands"]]
        out.append("]")
        out.append(
            "requires = ["
            + ", ".join(toml_str(r) for r in group.get("requires", []))
            + "]"
        )
        out.append("")
    return "\n".join(out)


def ci_setup_steps(profile: dict) -> str:
    commands = profile.get("ci_setup", [])
    if not commands:
        return ""
    lines = ["      - name: Install dependencies", "        run: |"]
    lines += [f"          {c}" for c in commands]
    return "\n".join(lines) + "\n\n"


def dependabot_updates(profile: dict) -> str:
    entries = [("github-actions", "/")]
    stack = profile.get("stack", [])
    if "python" in stack:
        entries.append(("pip", "/"))
    for directory in profile.get("node_dirs", []):
        entries.append(("npm", "/" if directory == "." else f"/{directory}"))
    if "go" in stack:
        entries.append(("gomod", "/"))
    if "rust" in stack:
        entries.append(("cargo", "/"))
    blocks = []
    for ecosystem, directory in entries:
        blocks.append(
            f'  - package-ecosystem: "{ecosystem}"\n'
            f'    directory: "{directory}"\n'
            "    schedule:\n"
            '      interval: "weekly"\n'
            "    open-pull-requests-limit: 5"
        )
    return "\n".join(blocks)


def build_variables(profile: dict, modules: list[str], flags: dict) -> dict:
    fragments = []
    for name in modules:
        fragment = REGISTRY["modules"][name].get("agents_fragment")
        if fragment:
            fragments.append(
                render_text(
                    (TEMPLATES / fragment).read_text(encoding="utf-8"), flags, {}
                ).strip()
            )
    return {
        "name": profile.get("name", "프로젝트"),
        "description": profile.get("description", "(한 줄 소개를 적는다)"),
        "date": profile.get("date")
        or dt.datetime.now(dt.UTC).astimezone().date().isoformat(),
        "harness_version": HARNESS_VERSION,
        "invariants": bullets(
            profile.get("invariants", []),
            "(아직 없음. 절대 깨지면 안 되는 조건을 1~3개 적는다)",
        ),
        "pitfalls": bullets(
            profile.get("pitfalls", []),
            "(아직 없음. 에이전트가 반복해서 걸리는 환경 문제를 발견하면 여기에 쌓는다)",
        ),
        "doc_table": md_table(("질문", "문서"), doc_rows(modules, flags)),
        "change_table": md_table(
            ("이런 변경이면", "같은 PR에서 갱신"), change_rows(modules, flags)
        ),
        "agents_fragments": ("\n\n".join(fragments) + "\n\n") if fragments else "",
        "modules_list": ", ".join(modules),
        "verify_toml": verify_toml(profile, modules),
        "ci_setup_steps": ci_setup_steps(profile),
        "dependabot_updates": dependabot_updates(profile),
        "default_branch": profile.get("default_branch", "main"),
    }


# ---------------------------------------------------------------------------
# 쓰기
# ---------------------------------------------------------------------------


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def merge_regions(existing: str, new: str) -> str:
    """기존 파일에서 harness 구간만 새 내용으로 바꾼다. 새로 생긴 구간은 끝에 붙인다."""
    new_regions = {m.group(1): m.group(0) for m in REGION_RE.finditer(new)}
    seen = set()

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        seen.add(name)
        return new_regions.get(name, match.group(0))

    merged = REGION_RE.sub(replace, existing)
    missing = [block for name, block in new_regions.items() if name not in seen]
    if missing:
        merged = merged.rstrip("\n") + "\n\n" + "\n\n".join(missing) + "\n"
    return merged


class Writer:
    def __init__(self, target: Path, dry_run: bool, force_tools: bool):
        self.target = target
        self.dry_run = dry_run
        self.force_tools = force_tools
        manifest_path = target / ".harness" / "manifest.json"
        # files는 [경로, sha256] 목록이다. "경로": "해시" 객체는 Gitleaks generic-api-key 오탐을 낸다.
        entries = (
            json.loads(manifest_path.read_text(encoding="utf-8")).get("files", [])
            if manifest_path.exists()
            else []
        )
        self.manifest = dict(entries)
        self.report: list[tuple[str, str, str]] = []

    def _write(self, path: Path, text: str, executable: bool) -> None:
        if self.dry_run:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if executable:
            path.chmod(path.stat().st_mode | 0o111)

    def put(self, dest: str, text: str, kind: str, executable: bool = False) -> None:
        path = self.target / dest
        if not path.exists():
            self._write(path, text, executable)
            if kind != "lines":
                self.manifest[dest] = sha(text)
            self.report.append(("생성", dest, ""))
            return
        current = path.read_text(encoding="utf-8")
        if kind == "lines":
            have = {line.strip() for line in current.splitlines()}
            missing = [
                line
                for line in text.splitlines()
                if line.strip()
                and not line.startswith("#")
                and line.strip() not in have
            ]
            if not missing:
                self.report.append(("유지", dest, "변경 없음"))
            else:
                block = "\n# project-harness가 추가\n" + "\n".join(missing) + "\n"
                self._write(path, current.rstrip("\n") + "\n" + block, executable)
                self.report.append(("갱신", dest, f"{len(missing)}줄 추가"))
        elif kind == "seed":
            self.report.append(("유지", dest, "이미 있음(사람 소유)"))
        elif kind == "managed":
            merged = merge_regions(current, text)
            if merged == current:
                self.report.append(("유지", dest, "변경 없음"))
            else:
                self._write(path, merged, executable)
                self.report.append(("갱신", dest, "harness 구간만"))
        elif kind == "tool":
            if current == text:
                self.report.append(("유지", dest, "변경 없음"))
            elif self.force_tools or self.manifest.get(dest) == sha(current):
                self._write(path, text, executable)
                self.manifest[dest] = sha(text)
                self.report.append(("갱신", dest, "새 버전"))
            else:
                self.report.append(
                    ("건너뜀", dest, "사람이 고친 파일. --force-tools로 덮어쓴다")
                )

    def link(self, dest: str, link_target: str) -> None:
        path = self.target / dest
        if path.exists() or path.is_symlink():
            self.report.append(("유지", dest, "이미 있음"))
            return
        if not self.dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.symlink(link_target, path, target_is_directory=True)
            except OSError:
                shutil.copytree((path.parent / link_target).resolve(), path)
        self.report.append(("생성", dest, f"→ {link_target}"))


def render(
    profile: dict, target: Path, dry_run: bool = False, force_tools: bool = False
) -> list[tuple[str, str, str]]:
    profile = fill_from_detection(profile, target)
    modules = resolve_modules(profile)
    flags = build_flags(profile, modules)
    variables = build_variables(profile, modules, flags)
    writer = Writer(target, dry_run, force_tools)

    seen: set[str] = set()
    links = []
    for name in modules:
        for spec in REGISTRY["modules"][name]["files"]:
            dest = spec["dest"]
            if dest in seen or ("when" in spec and not flags.get(spec["when"])):
                continue
            seen.add(dest)
            if spec["kind"] == "symlink":
                links.append(spec)
                continue
            raw = (TEMPLATES / spec["src"]).read_text(encoding="utf-8")
            text = render_text(raw, flags, variables)
            writer.put(dest, text, spec["kind"], spec.get("exec", False))
    for spec in links:
        writer.link(spec["dest"], spec["link"])

    # 프로필은 재실행("모듈 추가") 입력이므로 항상 최신으로 둔다.
    resolved = {**profile, "modules": modules, "harness_version": HARNESS_VERSION}
    writer.report.append(("기록", ".harness/profile.json", "재실행 입력"))
    if not dry_run:
        (target / ".harness").mkdir(parents=True, exist_ok=True)
        (target / ".harness" / "profile.json").write_text(
            json.dumps(resolved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        lines = [
            f"    {json.dumps([path, digest])}"
            for path, digest in sorted(writer.manifest.items())
        ]
        manifest = (
            "{\n"
            f'  "harness_version": "{HARNESS_VERSION}",\n'
            '  "note": "project-harness가 마지막으로 쓴 tool·seed 파일의 sha256. 재실행 때 사람이 고쳤는지 판단한다.",\n'
            '  "files": [\n' + ",\n".join(lines) + "\n  ]\n}\n"
        )
        (target / ".harness" / "manifest.json").write_text(manifest, encoding="utf-8")
    return writer.report


def explain(preset: str, profile: dict | None = None) -> str:
    profile = {**(profile or {}), "preset": preset}
    modules = resolve_modules(profile)
    flags = build_flags(profile, modules)
    lines = [f"프리셋 {preset}: {len(modules)}개 모듈"]
    for name in modules:
        spec = REGISTRY["modules"][name]
        files = [
            f["dest"] for f in spec["files"] if "when" not in f or flags.get(f["when"])
        ]
        lines.append(f"- {name} ({spec['title']}): {', '.join(dict.fromkeys(files))}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="프로젝트 하네스 생성")
    parser.add_argument("--profile", type=Path, help="인터뷰 결과 JSON")
    parser.add_argument("--target", type=Path, help="대상 저장소 경로")
    parser.add_argument("--dry-run", action="store_true", help="쓰지 않고 결과만 출력")
    parser.add_argument(
        "--force-tools", action="store_true", help="사람이 고친 tool 파일도 덮어쓴다"
    )
    parser.add_argument(
        "--explain-preset", metavar="PRESET", help="프리셋의 모듈·파일 목록 출력"
    )
    args = parser.parse_args(argv)

    profile = (
        json.loads(args.profile.read_text(encoding="utf-8")) if args.profile else None
    )
    if args.explain_preset:
        print(explain(args.explain_preset, profile))
        return 0
    if profile is None or args.target is None:
        parser.error("--profile과 --target이 필요하다")
    report = render(profile, args.target.resolve(), args.dry_run, args.force_tools)
    width = max((len(r[1]) for r in report), default=0)
    for action, dest, note in report:
        print(f"{action:4} {dest:<{width}}  {note}".rstrip())
    if args.dry_run:
        print("\n(dry-run: 아무것도 쓰지 않았다)")
    if any(r[0] == "건너뜀" for r in report):
        print(
            "\n건너뛴 파일이 있다. 사람이 고친 내용을 확인하고 필요하면 --force-tools로 다시 실행한다."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
