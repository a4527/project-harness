#!/usr/bin/env python3
"""변경된 파일에 해당하는 검사만 실행한다. 검사 그룹은 .harness/verify.toml에 있다.

사용법:
    python3 scripts/verify.py            # origin/<기본 브랜치> 대비 변경 + 작업 트리 변경
    python3 scripts/verify.py --all      # 모든 그룹 (CI)
    python3 scripts/verify.py --list     # 실행하지 않고 고른 그룹과 명령만 출력
    python3 scripts/verify.py --strict   # 도구가 없어 건너뛰는 그룹도 실패로 본다
    python3 scripts/verify.py --base main

Python 3.11 이상(tomllib)이 필요하다. project-harness가 생성했다.
"""

from __future__ import annotations

import argparse
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from functools import cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG = REPO_ROOT / ".harness" / "verify.toml"
DEFAULT_BASE = "origin/{{default_branch}}"


def load_groups(path: Path = CONFIG) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"{path.relative_to(REPO_ROOT)}가 없다.")
    groups = tomllib.loads(path.read_text(encoding="utf-8")).get("group", [])
    for group in groups:
        for key in ("name", "paths", "commands"):
            if key not in group:
                raise SystemExit(f"verify.toml 그룹에 '{key}'가 없다: {group}")
        group.setdefault("requires", [])
    return groups


@cache
def _glob_regex(pattern: str) -> re.Pattern[str]:
    """GitHub Actions paths 필터의 `*`(디렉터리 안)·`**`(모든 깊이) 의미로 바꾼다."""
    out = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def matches(path: str, pattern: str) -> bool:
    return _glob_regex(pattern).match(path) is not None


def select_groups(groups: list[dict], changed: list[str]) -> list[dict]:
    return [
        g for g in groups if any(matches(p, pat) for p in changed for pat in g["paths"])
    ]


def command_argv(command: str) -> list[str]:
    return [
        sys.executable if part == "{python}" else part for part in shlex.split(command)
    ]


def _git_lines(*args: str) -> list[str]:
    result = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} 실패: {result.stderr.strip()}")
    return [line for line in result.stdout.splitlines() if line]


def changed_files(base: str) -> list[str]:
    files: set[str] = set()
    try:
        files.update(_git_lines("diff", "--name-only", f"{base}...HEAD"))
    except SystemExit:
        print(
            f"참고: {base}를 찾지 못해 작업 트리 변경만 본다(원격이 없거나 fetch 전)."
        )
    files.update(_git_lines("diff", "--name-only", "HEAD") if _has_head() else [])
    files.update(_git_lines("ls-files", "--others", "--exclude-standard"))
    return sorted(files)


def _has_head() -> bool:
    return (
        subprocess.run(
            ["git", "rev-parse", "--verify", "-q", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="변경 경로에 맞는 검사 실행")
    parser.add_argument("--all", action="store_true", help="모든 검사 그룹 실행")
    parser.add_argument(
        "--list", action="store_true", help="실행하지 않고 고른 명령만 출력"
    )
    parser.add_argument(
        "--strict", action="store_true", help="도구가 없는 그룹도 실패로 본다"
    )
    parser.add_argument(
        "--base", default=DEFAULT_BASE, help=f"비교 기준 ref (기본 {DEFAULT_BASE})"
    )
    args = parser.parse_args(argv)

    groups = load_groups()
    if args.all:
        selected = groups
    else:
        changed = changed_files(args.base)
        if not changed:
            print(f"{args.base} 대비 변경된 파일이 없다.")
            return 0
        selected = select_groups(groups, changed)
        names = ", ".join(g["name"] for g in selected) or "없음"
        print(f"변경 파일 {len(changed)}개 → 검사 그룹: {names}")

    failed: list[str] = []
    skipped: list[str] = []
    for group in selected:
        print(f"\n== {group['name']}")
        missing = [tool for tool in group["requires"] if shutil.which(tool) is None]
        if missing:
            print(f"   건너뜀: {', '.join(missing)} 없음")
            skipped.append(group["name"])
            continue
        for command in group["commands"]:
            print(f"$ {command.replace('{python}', 'python')}")
            if args.list:
                continue
            if (
                subprocess.run(
                    command_argv(command), cwd=REPO_ROOT, check=False
                ).returncode
                != 0
            ):
                failed.append(f"{group['name']}: {command}")
                break

    print()
    if skipped:
        print(
            f"도구가 없어 건너뛴 그룹: {', '.join(skipped)} — 완료 근거로 쓰지 않는다."
        )
        if args.strict:
            failed += [f"{name}: 도구 없음" for name in skipped]
    if failed:
        print("실패:\n  " + "\n  ".join(failed))
        return 1
    if not args.list:
        print("검증 통과" if selected else "실행할 검사가 없다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
