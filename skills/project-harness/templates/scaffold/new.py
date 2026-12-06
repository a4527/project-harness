#!/usr/bin/env python3
"""결정(DEC)·ADR·작업(TASK)을 다음 번호로 추가한다. 번호를 사람이 고르지 않게 해 어긋남을 막는다.

사용법:
    python3 scripts/new.py decision "제목" [--adr] [--status Proposed]
    python3 scripts/new.py task "제목" [--priority P1] [--prefix T]

project-harness가 생성했다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS = REPO_ROOT / "docs"
DECISIONS = DOCS / "DECISIONS.md"
TASKS = DOCS / "TASKS.md"
ADR_DIR = DOCS / "adr"

# 정의된 결정(표 행·제목)만 센다. 규칙 설명 속 예시 번호는 세지 않는다.
DEC_DEF_RE = re.compile(r"^(?:\|\s*`?|#{2,4}\s+)DEC-(\d{4})\b", re.MULTILINE)
ADR_FILE_RE = re.compile(r"^ADR-(\d{4})-")
TASK_ROW_RE = re.compile(r"^\|\s*([A-Z]+)-(\d+)\s*\|", re.MULTILINE)


def slugify(title: str) -> str:
    # 브랜치·파일 이름에 쓰므로 ASCII만 남긴다(한글 제목이면 비어서 ID만 쓴다).
    slug = re.sub(r"[^a-z0-9\s_-]", "", title.lower())
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    return slug[:60].strip("-")


def next_decision_number() -> int:
    numbers = [
        int(n) for n in DEC_DEF_RE.findall(DECISIONS.read_text(encoding="utf-8"))
    ]
    if ADR_DIR.is_dir():
        numbers += [
            int(m.group(1))
            for p in ADR_DIR.iterdir()
            if (m := ADR_FILE_RE.match(p.name))
        ]
    return max(numbers, default=0) + 1


def new_decision(title: str, adr: bool, status: str) -> int:
    if not DECISIONS.exists():
        print("docs/DECISIONS.md가 없다.", file=sys.stderr)
        return 1
    number = next_decision_number()
    dec_id = f"DEC-{number:04d}"
    today = dt.datetime.now(dt.UTC).astimezone().date().isoformat()
    lines = [f"\n### {dec_id} · {title}\n", f"- 결정일: {today} · 상태: {status}"]
    if adr:
        template = ADR_DIR / "_TEMPLATE.md"
        if not template.exists():
            print(
                "docs/adr/_TEMPLATE.md가 없다(adr 모듈이 꺼져 있다).", file=sys.stderr
            )
            return 1
        adr_name = f"ADR-{number:04d}-{slugify(title) or 'decision'}.md"
        body = template.read_text(encoding="utf-8")
        body = body.replace("ADR-XXXX: 제목", f"ADR-{number:04d}: {title}")
        body = body.replace("DEC-XXXX", dec_id).replace("YYYY-MM-DD", today)
        body = body.replace("- 상태: Proposed", f"- 상태: {status}")
        (ADR_DIR / adr_name).write_text(body, encoding="utf-8")
        lines.append(f"- 상세: [ADR-{number:04d}](adr/{adr_name})")
        print(f"생성: docs/adr/{adr_name}")
    else:
        lines.append("- 결정·이유: ")
    text = (
        DECISIONS.read_text(encoding="utf-8").rstrip("\n")
        + "\n"
        + "\n".join(lines)
        + "\n"
    )
    DECISIONS.write_text(text, encoding="utf-8")
    print(f"추가: {dec_id} → docs/DECISIONS.md")
    return 0


def new_task(title: str, priority: str, prefix: str) -> int:
    if not TASKS.exists():
        print("docs/TASKS.md가 없다.", file=sys.stderr)
        return 1
    text = TASKS.read_text(encoding="utf-8")
    numbers = [int(n) for p, n in TASK_ROW_RE.findall(text) if p == prefix]
    task_id = f"{prefix}-{max(numbers, default=0) + 1:02d}"
    row = f"| {task_id} | {priority} | TODO | {title} |"
    lines = text.rstrip("\n").split("\n")
    # 마지막 표 행 뒤에 넣는다. 표가 없으면 끝에 표를 만든다.
    last_row = max(
        (i for i, line in enumerate(lines) if line.startswith("|")), default=None
    )
    if last_row is None:
        lines += [
            "",
            "| ID | 우선순위 | 상태 | 작업 / 완료 기준 |",
            "| --- | --- | --- | --- |",
            row,
        ]
    else:
        lines.insert(last_row + 1, row)
    TASKS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"추가: {task_id} → docs/TASKS.md")
    slug = slugify(title)
    print(f"브랜치 예: feature/{task_id.lower()}{'-' + slug if slug else ''}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="결정·작업을 다음 번호로 추가")
    sub = parser.add_subparsers(dest="kind", required=True)
    dec = sub.add_parser("decision", help="DEC(와 ADR) 추가")
    dec.add_argument("title")
    dec.add_argument("--adr", action="store_true", help="같은 번호의 ADR 파일도 만든다")
    dec.add_argument("--status", default="Proposed")
    task = sub.add_parser("task", help="TASK 추가")
    task.add_argument("title")
    task.add_argument("--priority", default="P2", choices=["P0", "P1", "P2", "P3"])
    task.add_argument("--prefix", default="T", help="ID 접두사(기본 T)")
    args = parser.parse_args(argv)
    if args.kind == "decision":
        return new_decision(args.title, args.adr, args.status)
    return new_task(args.title, args.priority, args.prefix.upper())


if __name__ == "__main__":
    raise SystemExit(main())
