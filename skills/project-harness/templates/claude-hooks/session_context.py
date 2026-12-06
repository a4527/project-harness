#!/usr/bin/env python3
"""Claude Code SessionStart hook: 현재 브랜치·변경·진행 중 작업·다음 세션 시작점을 대화에 넣는다.

출력은 짧게 유지한다(세션마다 컨텍스트를 쓴다). project-harness가 생성했다.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MAX_LINES = 8


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def in_progress_tasks() -> list[str]:
    tasks = REPO_ROOT / "docs" / "TASKS.md"
    if not tasks.exists():
        return []
    rows = re.findall(
        r"^\|\s*([A-Z]+-\d+)\s*\|\s*(P\d)\s*\|\s*(IN PROGRESS|BLOCKED)\s*\|\s*([^|]*)\|",
        tasks.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    return [
        f"{tid} [{status}] {title.strip()[:100]}" for tid, _p, status, title in rows
    ][:MAX_LINES]


def next_session() -> list[str]:
    progress = REPO_ROOT / "docs" / "PROGRESS.md"
    if not progress.exists():
        return []
    match = re.search(
        r"^## 다음 세션 시작점\n(.*?)(?=^## |\Z)",
        progress.read_text(encoding="utf-8"),
        re.S | re.M,
    )
    if not match:
        return []
    # "- 진행 중:"처럼 값이 비어 있는 항목은 건너뛴다.
    lines = [
        line
        for line in match.group(1).splitlines()
        if line.startswith("- ") and line.split(":", 1)[-1].strip()
    ]
    return lines[:MAX_LINES]


def main() -> int:
    out = []
    branch = git("branch", "--show-current")
    if branch:
        changed = git("status", "--short").splitlines()
        out.append(f"브랜치: {branch} · 커밋하지 않은 변경 {len(changed)}개")
    tasks = in_progress_tasks()
    if tasks:
        out.append("진행 중·막힌 작업(docs/TASKS.md):")
        out += [f"  {t}" for t in tasks]
    start = next_session()
    if start:
        out.append("다음 세션 시작점(docs/PROGRESS.md):")
        out += [f"  {line}" for line in start]
    if out:
        print("[project-harness 세션 상황]\n" + "\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
