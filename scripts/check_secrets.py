#!/usr/bin/env python3
"""민감한 파일명과 대용량 파일을 Git index에서 거부한다. 내용의 비밀값은 Gitleaks가 검사한다.

사용법:
    check_secrets.py            # 스테이징된 파일(pre-commit)
    check_secrets.py --tracked  # 추적 중인 모든 파일(pre-push)
대용량 한도는 HARNESS_MAX_FILE_BYTES(기본 5MB)로 바꾼다. --tracked에서는 크기를 보지 않는다.
"""

import os
import subprocess
import sys
from pathlib import PurePosixPath

BLOCKED_NAMES = {
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "credentials",
    "credentials.json",
    "secrets.json",
    ".npmrc",
    ".pypirc",
    ".netrc",
}
BLOCKED_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore",
    ".tfvars",
    ".tfstate",
}
DEFAULT_MAX_BYTES = 5 * 1024 * 1024


def blocked_path(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    if name.endswith((".example", ".sample")):
        return False
    return (
        name == ".env"
        or name.startswith(".env.")
        or name in BLOCKED_NAMES
        or name.endswith(("service-account.json", ".tfstate.backup"))
        or ("credential" in name and name.endswith(".json"))
        or PurePosixPath(name).suffix in BLOCKED_SUFFIXES
    )


def staged_size(path: str) -> int:
    result = subprocess.run(
        ("git", "cat-file", "-s", f":{path}"),
        capture_output=True,
        text=True,
        check=False,
    )
    return int(result.stdout.strip()) if result.returncode == 0 else 0


def main() -> int:
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] != "--tracked"):
        print("Usage: check_secrets.py [--tracked]", file=sys.stderr)
        return 2
    tracked = len(sys.argv) == 2
    command = (
        ("git", "ls-files", "--cached", "-z")
        if tracked
        else ("git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    )
    raw_paths = subprocess.check_output(command, stderr=subprocess.PIPE)
    paths = [
        raw.decode("utf-8", "surrogateescape")
        for raw in filter(None, raw_paths.split(b"\0"))
    ]

    sensitive = [p for p in paths if blocked_path(p)]
    max_bytes = int(os.environ.get("HARNESS_MAX_FILE_BYTES", DEFAULT_MAX_BYTES))
    large = (
        [] if tracked else [(p, s) for p in paths if (s := staged_size(p)) > max_bytes]
    )

    if sensitive:
        print("Blocked: 민감한 파일명:", file=sys.stderr)
        for path in sensitive:
            print(f"  {path}", file=sys.stderr)
    if large:
        print(f"Blocked: {max_bytes} bytes를 넘는 파일:", file=sys.stderr)
        for path, size in large:
            print(f"  {path} ({size} bytes)", file=sys.stderr)
        print(
            "  의도한 파일이면 HARNESS_MAX_FILE_BYTES로 한도를 올리거나 Git LFS를 쓴다.",
            file=sys.stderr,
        )
    if sensitive or large:
        return 1
    print("Tracked filename check passed." if tracked else "Staged file check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
