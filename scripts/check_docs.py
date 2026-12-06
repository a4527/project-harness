#!/usr/bin/env python3
"""문서 간 참조가 깨지지 않았는지 기계적으로 검사한다.

- 상대 링크의 파일과 `#anchor`가 존재한다(GitHub heading slug와 `<a id>` 기준).
- docs/DECISIONS.md가 있으면: 참조한 `DEC-XXXX`가 정의돼 있고, docs/adr/의 ADR 파일이 모두 링크돼 있다.
- docs/TASKS.md가 있으면: 작업 ID가 중복되지 않고 상태값이 허용된 값이다.

사용법: python3 scripts/check_docs.py   (문제가 있으면 목록을 출력하고 종료 코드 1)
project-harness가 생성했다.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

REPO_ROOT = Path(__file__).resolve().parents[1]

# 당시 상태를 보존하는 기록 문서는 링크 검사에서 제외한다.
# 프로젝트별 제외 경로는 .harness/profile.json의 "docs_exclude"에 둔다(예: 생성 전 템플릿 폴더).
DEFAULT_EXCLUDES = ("docs/archive/",)


def excluded_prefixes(root: Path) -> tuple[str, ...]:
    profile = root / ".harness" / "profile.json"
    extra: list[str] = []
    if profile.exists():
        try:
            extra = json.loads(profile.read_text(encoding="utf-8")).get(
                "docs_exclude", []
            )
        except json.JSONDecodeError:
            extra = []
    return (*DEFAULT_EXCLUDES, *extra)


SKIP_PARTS = {"node_modules", ".venv", "venv", ".git", "dist", "build", ".tools"}

TASK_STATUSES = {"TODO", "IN PROGRESS", "DONE", "BLOCKED", "CANCELLED"}

LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
ANCHOR_ID_RE = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"", re.IGNORECASE)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
# `\b`는 "DEC-0003의"처럼 한글 조사가 붙으면 경계로 보지 않으므로 앞뒤를 직접 막는다.
DEC_REF_RE = re.compile(r"(?<![\w-])DEC-(\d{4})(?!\d)")
DEC_DEF_RE = re.compile(r"^(?:\|\s*`?|#{2,4}\s+)DEC-(\d{4})\b", re.MULTILINE)
ADR_FILE_RE = re.compile(r"^ADR-(\d{4})-.+\.md$")
TASK_ROW_RE = re.compile(
    r"^\|\s*([A-Z]+-\d+)\s*\|\s*(P\d)\s*\|\s*([^|]+?)\s*\|", re.MULTILINE
)


def markdown_files(root: Path) -> list[Path]:
    excludes = excluded_prefixes(root)
    result = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if any(part in SKIP_PARTS for part in rel.parts):
            continue
        if rel.as_posix().startswith(excludes):
            continue
        result.append(path)
    return result


def strip_code(text: str) -> str:
    """펜스 코드 블록과 인라인 코드 안의 링크·ID는 검사하지 않는다."""
    lines = []
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            lines.append("")
            continue
        lines.append("" if in_fence else re.sub(r"`[^`]*`", "", line))
    return "\n".join(lines)


def github_slug(heading: str) -> str:
    text = re.sub(r"<[^>]+>", "", heading)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("`", "").strip().lower()
    kept = [
        c for c in text if c in " -_" or unicodedata.category(c)[0] in ("L", "N", "M")
    ]
    return "".join(kept).replace(" ", "-")


def anchors_of(path: Path, cache: dict[Path, set[str]]) -> set[str]:
    if path not in cache:
        anchors: set[str] = set()
        counts: dict[str, int] = {}
        text = path.read_text(encoding="utf-8")
        anchors.update(ANCHOR_ID_RE.findall(text))
        in_fence = False
        for line in text.splitlines():
            if FENCE_RE.match(line):
                in_fence = not in_fence
                continue
            match = None if in_fence else HEADING_RE.match(line)
            if match:
                slug = github_slug(match.group(2))
                seen = counts.get(slug, 0)
                anchors.add(slug if seen == 0 else f"{slug}-{seen}")
                counts[slug] = seen + 1
        cache[path] = anchors
    return cache[path]


def check_links(root: Path, files: list[Path]) -> list[str]:
    problems = []
    cache: dict[Path, set[str]] = {}
    for path in files:
        rel = path.relative_to(root).as_posix()
        for target in LINK_RE.findall(strip_code(path.read_text(encoding="utf-8"))):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            file_part, _, anchor = target.partition("#")
            dest = (
                path if not file_part else (path.parent / unquote(file_part)).resolve()
            )
            if not dest.exists():
                problems.append(f"{rel}: 링크 대상 없음 → {target}")
            elif (
                anchor
                and dest.suffix == ".md"
                and unquote(anchor) not in anchors_of(dest, cache)
            ):
                problems.append(f"{rel}: anchor 없음 → {target}")
    return problems


def check_decisions(root: Path, files: list[Path]) -> list[str]:
    decisions = root / "docs" / "DECISIONS.md"
    if not decisions.exists():
        return []
    decisions_text = decisions.read_text(encoding="utf-8")
    defined = set(DEC_DEF_RE.findall(decisions_text))
    problems = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        text = strip_code(path.read_text(encoding="utf-8"))
        for number in sorted(set(DEC_REF_RE.findall(text))):
            if number not in defined:
                problems.append(f"{rel}: DECISIONS.md에 없는 DEC-{number} 참조")
    adr_dir = root / "docs" / "adr"
    if adr_dir.is_dir():
        for adr in sorted(adr_dir.glob("ADR-*.md")):
            if ADR_FILE_RE.match(adr.name) and f"adr/{adr.name}" not in decisions_text:
                problems.append(
                    f"docs/adr/{adr.name}: DECISIONS.md가 이 ADR을 링크하지 않음"
                )
    return problems


def check_tasks(root: Path) -> list[str]:
    tasks = root / "docs" / "TASKS.md"
    if not tasks.exists():
        return []
    problems = []
    seen: set[str] = set()
    for task_id, _priority, status in TASK_ROW_RE.findall(
        tasks.read_text(encoding="utf-8")
    ):
        if task_id in seen:
            problems.append(f"docs/TASKS.md: 작업 ID 중복 {task_id}")
        seen.add(task_id)
        if status not in TASK_STATUSES:
            problems.append(
                f"docs/TASKS.md: {task_id} 상태값 '{status}'은 허용되지 않음"
            )
    return problems


def run(root: Path = REPO_ROOT) -> list[str]:
    files = markdown_files(root)
    return check_links(root, files) + check_decisions(root, files) + check_tasks(root)


def main() -> int:
    problems = run()
    for problem in problems:
        print(problem)
    if problems:
        print(f"\n문서 검사 실패: {len(problems)}건", file=sys.stderr)
        return 1
    print("문서 검사 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
