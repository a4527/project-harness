"""테스트 공용: 스킬 스크립트 import와 임시 저장소 생성."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "project-harness"
sys.path.insert(0, str(SKILL / "scripts"))

import detect
import render

__all__ = ["TempRepo", "actions", "detect", "git", "profile", "render", "run_py"]


BASE_PROFILE = {
    "name": "demo",
    "description": "테스트용 프로젝트",
    "public": True,
    "design_api": True,
    "design_data": True,
    "product_flows": True,
    "invariants": ["사용자 데이터는 요청 후 30일 안에 지운다"],
    "date": "2026-12-06",
    "stack": ["python"],
    "verify_groups": [
        {
            "name": "python",
            "paths": ["**/*.py"],
            "commands": ["{python} -c pass"],
            "requires": [],
        }
    ],
    "ci_setup": [],
    "node_dirs": [],
}


def profile(**overrides) -> dict:
    return {**BASE_PROFILE, **overrides}


class TempRepo:
    """git init된 임시 디렉터리. with 문으로 쓴다."""

    def __enter__(self) -> Path:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name)
        git(self.path, "init", "-q", "-b", "main")
        git(self.path, "config", "user.email", "test@example.com")
        git(self.path, "config", "user.name", "test")
        return self.path

    def __exit__(self, *exc) -> None:
        self._tmp.cleanup()


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )


def run_py(
    cwd: Path, script: str, *args: str, stdin: str | None = None
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, script, *args],
        cwd=cwd,
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


def actions(report) -> dict[str, str]:
    return {dest: action for action, dest, _note in report}


def dump(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)
