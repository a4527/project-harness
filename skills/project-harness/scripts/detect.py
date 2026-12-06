#!/usr/bin/env python3
"""대상 저장소를 읽어 스택·검사 명령·기존 문서를 추정한다(표준 라이브러리만 사용).

출력은 JSON이다. 인터뷰에서 이미 알 수 있는 것을 다시 묻지 않고, render.py가 기본
검사 그룹(verify_groups)과 CI 설치 명령(ci_setup)을 만들 때 쓴다.

사용법: python3 detect.py <target-dir>
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    "target",
    ".terraform",
    "__pycache__",
}


def _walk(root: Path, max_depth: int = 3):
    stack = [(root, 0)]
    while stack:
        current, depth = stack.pop()
        try:
            entries = sorted(current.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name not in SKIP_DIRS and depth < max_depth:
                    stack.append((entry, depth + 1))
            else:
                yield entry


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _git_remote(root: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return ""
    return out.stdout.strip()


def _python_info(root: Path, files: list[Path]) -> dict | None:
    if (
        not any(p.suffix == ".py" for p in files)
        and not (root / "pyproject.toml").exists()
    ):
        return None
    texts = " ".join(
        _read(root / name)
        for name in (
            "pyproject.toml",
            "requirements.txt",
            "requirements-dev.txt",
            "setup.cfg",
        )
    ).lower()
    uses_ruff = "ruff" in texts
    uses_pytest = (
        "pytest" in texts
        or (root / "pytest.ini").exists()
        or (root / "conftest.py").exists()
    )
    commands = []
    if uses_ruff:
        commands += ["{python} -m ruff check .", "{python} -m ruff format --check ."]
    if uses_pytest:
        commands.append("{python} -m pytest -q")
    elif (root / "tests").is_dir():
        commands.append("{python} -m unittest discover -s tests")
    setup = []
    for name in ("requirements-dev.txt", "requirements.txt"):
        if (root / name).exists():
            setup.append(f"python -m pip install -r {name}")
            break
    else:
        pyproject = _read(root / "pyproject.toml")
        if re.search(r"^\s*dev\s*=", pyproject, re.MULTILINE):
            setup.append('python -m pip install -e ".[dev]"')
        elif pyproject:
            setup.append("python -m pip install -e .")
    # `[tool.ruff]`·`[tool.pytest]` 설정만 있고 의존성 목록에 없으면 CI에서 따로 설치한다.
    declared = " ".join(
        _read(root / name) for name in ("requirements.txt", "requirements-dev.txt")
    ).lower() + " ".join(
        re.findall(r"[\"'](?:ruff|pytest)\b", _read(root / "pyproject.toml"))
    )
    extra = [
        tool
        for tool, used in (("ruff", uses_ruff), ("pytest", uses_pytest))
        if used and tool not in declared
    ]
    if extra:
        setup.append("python -m pip install " + " ".join(extra))
    return {
        "group": {
            "name": "python",
            "paths": ["**/*.py", "pyproject.toml", "requirements*.txt"],
            "commands": commands,
            "requires": [],
        },
        "setup": setup,
    }


def _node_info(root: Path, files: list[Path]) -> list[dict]:
    results = []
    for package in [p for p in files if p.name == "package.json"]:
        try:
            scripts = json.loads(_read(package) or "{}").get("scripts", {})
        except json.JSONDecodeError:
            continue
        rel = package.parent.relative_to(root).as_posix()
        prefix = [] if rel == "." else ["--prefix", rel]
        run = " ".join(["npm", *prefix, "run"])
        commands = [
            f"{run} {name}" for name in ("lint", "build", "test") if name in scripts
        ]
        if not commands:
            continue
        lock = (package.parent / "package-lock.json").exists()
        install = " ".join(["npm", *prefix, "ci" if lock else "install"])
        name = "node" if rel == "." else f"node-{rel.replace('/', '-')}"
        results.append(
            {
                "group": {
                    "name": name,
                    "paths": ["package.json", "src/**"]
                    if rel == "."
                    else [f"{rel}/**"],
                    "commands": [install, *commands],
                    "requires": ["npm"],
                },
                "setup": [],
                "dir": rel,
            }
        )
    return results


def detect(root: Path) -> dict:
    files = list(_walk(root))
    stack: list[str] = []
    groups: list[dict] = []
    ci_setup: list[str] = []
    node_dirs: list[str] = []

    python = _python_info(root, files)
    if python:
        stack.append("python")
        if python["group"]["commands"]:
            groups.append(python["group"])
        ci_setup += python["setup"]

    node = _node_info(root, files)
    if node or (root / "package.json").exists():
        stack.append("node")
    for info in node:
        groups.append(info["group"])
        node_dirs.append(info["dir"])

    tf_dirs = sorted(
        {p.parent.relative_to(root).as_posix() for p in files if p.suffix == ".tf"}
    )
    if tf_dirs:
        stack.append("terraform")
        groups.append(
            {
                "name": "terraform",
                "paths": ["**/*.tf"],
                "commands": ["terraform fmt -check -recursive"],
                "requires": ["terraform"],
            }
        )

    if (root / "go.mod").exists():
        stack.append("go")
        groups.append(
            {
                "name": "go",
                "paths": ["**/*.go", "go.mod", "go.sum"],
                "commands": ["go vet ./...", "go test ./..."],
                "requires": ["go"],
            }
        )

    if (root / "Cargo.toml").exists():
        stack.append("rust")
        groups.append(
            {
                "name": "rust",
                "paths": ["**/*.rs", "Cargo.toml", "Cargo.lock"],
                "commands": ["cargo fmt --check", "cargo test"],
                "requires": ["cargo"],
            }
        )

    remote = _git_remote(root)
    docs = sorted(
        p.relative_to(root).as_posix()
        for p in files
        if p.suffix == ".md"
        and (p.parent == root or "docs" in p.relative_to(root).parts)
    )
    return {
        "stack": stack,
        "github": "github.com" in remote,
        "remote": remote,
        "verify_groups": groups,
        "ci_setup": ci_setup,
        "node_dirs": node_dirs,
        "existing_docs": docs,
        "has_agents_md": (root / "AGENTS.md").exists(),
        "has_claude_md": (root / "CLAUDE.md").exists(),
        "empty": not files,
    }


def main() -> int:
    if len(sys.argv) != 2:
        print("사용법: detect.py <target-dir>", file=sys.stderr)
        return 2
    root = Path(sys.argv[1]).resolve()
    if not root.is_dir():
        print(f"디렉터리가 아니다: {root}", file=sys.stderr)
        return 2
    print(json.dumps(detect(root), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
