#!/usr/bin/env python3
"""Claude Code PreToolUse hook: 위험한 명령·파일 접근을 막거나(deny) 확인을 요청한다(ask).

AGENTS.md "위험한 작업" 절과 같은 목록이다. Codex 등 hook이 없는 도구는 그 문장 규칙을 따른다.
입력: stdin JSON(tool_name, tool_input). 출력: hookSpecificOutput JSON. project-harness가 생성했다.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import PurePosixPath

DEFAULT_BRANCH = "{{default_branch}}"

# (패턴, 이유) — 사용자가 직접 요청했어도 에이전트가 실행하지 않는다.
DENY_COMMANDS = [
    (
        r"\bgit\s+push\b.*\s(--force|-f)\b(?!-with-lease)",
        "강제 push는 사람이 직접 한다",
    ),
    (
        rf"\bgit\s+push\b(?=.*--force-with-lease)(?=.*\b{DEFAULT_BRANCH}\b)",
        f"{DEFAULT_BRANCH} 브랜치 재작성은 사람이 직접 한다",
    ),
    (
        r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r)[a-zA-Z]*\s+(/|~|\$HOME|\.|\.\.|\*)(\s|/?$)",
        "루트·홈·저장소 전체 삭제",
    ),
]

# 실행 전 사용자 확인을 받는다.
ASK_COMMANDS = [
    (r"\bgit\s+reset\s+--hard\b", "커밋하지 않은 변경이 사라진다"),
    (r"\bgit\s+clean\s+-[a-zA-Z]*f", "추적하지 않는 파일이 지워진다"),
    (r"\bgit\s+push\b.*--force-with-lease", "원격 이력을 덮어쓴다"),
    (r"\bgit\s+branch\s+-D\b", "병합되지 않은 브랜치가 지워질 수 있다"),
    (r"\bterraform\s+(apply|destroy|import|state\s+(rm|mv))\b", "실제 인프라를 바꾼다"),
    (r"\b(kubectl|helm)\s+(delete|uninstall|apply)\b", "클러스터 리소스를 바꾼다"),
    (
        r"\baws\s+\S+\s+(delete|remove|terminate|put|update|create)[\w-]*",
        "AWS 리소스를 바꾼다",
    ),
    (r"\b(DROP|TRUNCATE)\s+(TABLE|DATABASE|SCHEMA)\b", "데이터를 지운다"),
    (
        r"\bgh\s+(pr\s+merge|release\s+create|repo\s+(delete|edit))\b",
        "GitHub에 되돌리기 어려운 변경",
    ),
]

ENV_TOKEN_RE = re.compile(r"(^|[\s/'\"=<])\.env(\.[\w-]+)?(?=$|[\s'\";|&>)])")
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore"}
SECRET_NAMES = {
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "credentials",
    "credentials.json",
    ".netrc",
}


def secret_file(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    if name.endswith((".example", ".sample", ".template")):
        return False
    return (
        name == ".env"
        or name.startswith(".env.")
        or name in SECRET_NAMES
        or PurePosixPath(name).suffix in SECRET_SUFFIXES
    )


def env_reference(command: str) -> bool:
    for match in ENV_TOKEN_RE.finditer(command):
        suffix = match.group(2) or ""
        if suffix not in (".example", ".sample", ".template"):
            return True
    return False


def decide(payload: dict) -> tuple[str, str] | None:
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}
    if tool == "Bash":
        command = tool_input.get("command", "")
        for pattern, reason in DENY_COMMANDS:
            if re.search(pattern, command, re.IGNORECASE):
                return "deny", reason
        if env_reference(command):
            return "deny", ".env 파일 내용은 에이전트가 읽거나 출력하지 않는다"
        for pattern, reason in ASK_COMMANDS:
            if re.search(pattern, command, re.IGNORECASE):
                return "ask", reason
        return None
    path = tool_input.get("file_path") or tool_input.get("path") or ""
    if path and secret_file(path):
        return (
            "deny",
            f"비밀값 파일({PurePosixPath(path).name})은 에이전트가 읽거나 쓰지 않는다",
        )
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    decision = decide(payload)
    if decision is None:
        return 0
    verdict, reason = decision
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": verdict,
                "permissionDecisionReason": f"[project-harness] {reason}",
            }
        },
        sys.stdout,
        ensure_ascii=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
