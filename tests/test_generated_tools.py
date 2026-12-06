"""생성된 스크립트·hook이 대상 저장소에서 실제로 동작하는지 확인한다."""

from __future__ import annotations

import json
import os
import subprocess
import unittest

from helpers import TempRepo, detect, git, profile, render, run_py


def commit(repo, message: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "commit", "-qm", message],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, **(env or {})},
    )


class GitHookTest(unittest.TestCase):
    """Gitleaks가 없어도 앞 단계 검사를 확인할 수 있게, gitleaks 대신 통과하는 가짜를 둔다."""

    def setUp(self):
        self._ctx = TempRepo()
        self.repo = self._ctx.__enter__()
        render.render(profile(preset="small"), self.repo)
        tools = self.repo / ".tools"
        tools.mkdir()
        fake = tools / "gitleaks"
        fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake.chmod(0o755)
        (self.repo / ".gitignore").write_text(".tools/\n", encoding="utf-8")
        git(self.repo, "config", "core.hooksPath", ".githooks")
        git(self.repo, "add", "-A")

    def tearDown(self):
        self._ctx.__exit__(None, None, None)

    def test_direct_commit_to_main_is_blocked_unless_allowed(self):
        self.assertNotEqual(commit(self.repo, "chore: init").returncode, 0)
        allowed = commit(self.repo, "chore: init", {"HARNESS_ALLOW_MAIN_COMMIT": "1"})
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def _on_branch(self):
        commit(self.repo, "chore: init", {"HARNESS_ALLOW_MAIN_COMMIT": "1"})
        git(self.repo, "switch", "-qc", "feature/x")

    def test_non_conventional_message_is_blocked(self):
        self._on_branch()
        (self.repo / "a.txt").write_text("a\n", encoding="utf-8")
        git(self.repo, "add", "a.txt")
        self.assertNotEqual(commit(self.repo, "고침").returncode, 0)
        self.assertEqual(commit(self.repo, "fix(api): 빈 응답 처리").returncode, 0)

    def test_env_file_is_blocked(self):
        self._on_branch()
        (self.repo / ".env").write_text("A=1\n", encoding="utf-8")
        git(self.repo, "add", "-f", ".env")
        result = commit(self.repo, "feat: env")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".env", result.stderr)

    def test_env_example_is_allowed(self):
        self._on_branch()
        (self.repo / ".env.example").write_text("A=\n", encoding="utf-8")
        git(self.repo, "add", ".env.example")
        self.assertEqual(commit(self.repo, "docs: env example").returncode, 0)

    def test_large_file_is_blocked(self):
        self._on_branch()
        (self.repo / "big.bin").write_bytes(b"0" * 2048)
        git(self.repo, "add", "big.bin")
        result = commit(self.repo, "feat: big", {"HARNESS_MAX_FILE_BYTES": "1024"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("big.bin", result.stderr)


class VerifyScriptTest(unittest.TestCase):
    def test_changed_paths_select_matching_groups(self):
        with TempRepo() as repo:
            groups = [
                {
                    "name": "py",
                    "paths": ["**/*.py"],
                    "commands": ["{python} -c pass"],
                    "requires": [],
                },
                {
                    "name": "web",
                    "paths": ["web/**"],
                    "commands": ["{python} -c pass"],
                    "requires": [],
                },
            ]
            render.render(profile(preset="small", verify_groups=groups), repo)
            (repo / "src").mkdir()
            (repo / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
            result = run_py(repo, "scripts/verify.py", "--list")
            self.assertIn("검사 그룹: py", result.stdout)
            self.assertNotIn("== web", result.stdout)

    def test_missing_tool_is_skipped_but_fails_in_strict_mode(self):
        with TempRepo() as repo:
            groups = [
                {
                    "name": "x",
                    "paths": ["**"],
                    "commands": ["nope-tool"],
                    "requires": ["nope-tool-xyz"],
                }
            ]
            render.render(profile(preset="small", verify_groups=groups), repo)
            self.assertEqual(run_py(repo, "scripts/verify.py", "--all").returncode, 0)
            self.assertEqual(
                run_py(repo, "scripts/verify.py", "--all", "--strict").returncode, 1
            )

    def test_failing_command_fails(self):
        with TempRepo() as repo:
            groups = [
                {
                    "name": "x",
                    "paths": ["**"],
                    "commands": ["{python} -c 'raise SystemExit(3)'"],
                    "requires": [],
                }
            ]
            render.render(profile(preset="small", verify_groups=groups), repo)
            self.assertEqual(run_py(repo, "scripts/verify.py", "--all").returncode, 1)


class NewScriptTest(unittest.TestCase):
    def test_task_ids_increase(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            run_py(repo, "scripts/new.py", "task", "첫 작업")
            result = run_py(
                repo, "scripts/new.py", "task", "로그인 유지", "--priority", "P1"
            )
            self.assertIn("T-03", result.stdout)
            self.assertIn(
                "| T-03 | P1 | TODO | 로그인 유지 |",
                (repo / "docs" / "TASKS.md").read_text(encoding="utf-8"),
            )

    def test_branch_suggestion_is_ascii(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            result = run_py(repo, "scripts/new.py", "task", "로그인 유지 기간")
            branch = next(
                line for line in result.stdout.splitlines() if "브랜치" in line
            ).split(": ")[1]
            self.assertTrue(branch.isascii(), branch)

    def test_decision_with_adr_uses_same_number_and_passes_lint(self):
        with TempRepo() as repo:
            render.render(profile(preset="full"), repo)
            run_py(repo, "scripts/new.py", "decision", "작은 결정")
            result = run_py(repo, "scripts/new.py", "decision", "Use SQLite", "--adr")
            self.assertIn("DEC-0002", result.stdout)
            self.assertTrue((repo / "docs" / "adr" / "ADR-0002-use-sqlite.md").exists())
            lint = run_py(repo, "scripts/check_docs.py")
            self.assertEqual(lint.returncode, 0, lint.stdout)


class CheckDocsTest(unittest.TestCase):
    def test_reports_broken_links_and_unknown_ids(self):
        with TempRepo() as repo:
            render.render(profile(preset="service"), repo)
            prd = repo / "docs" / "PRD.md"
            prd.write_text(
                prd.read_text(encoding="utf-8") + "\n[x](NOPE.md) DEC-0042를 따른다\n",
                encoding="utf-8",
            )
            result = run_py(repo, "scripts/check_docs.py")
            self.assertEqual(result.returncode, 1)
            self.assertIn("NOPE.md", result.stdout)
            self.assertIn("DEC-0042", result.stdout)

    def test_profile_docs_exclude_skips_paths(self):
        with TempRepo() as repo:
            render.render(profile(preset="service", docs_exclude=["templates/"]), repo)
            (repo / "templates").mkdir()
            (repo / "templates" / "T.md").write_text("[x](NOPE.md)\n", encoding="utf-8")
            self.assertEqual(run_py(repo, "scripts/check_docs.py").returncode, 0)
            (repo / "docs" / "B.md").write_text("[x](NOPE.md)\n", encoding="utf-8")
            self.assertEqual(run_py(repo, "scripts/check_docs.py").returncode, 1)


class ClaudeGuardTest(unittest.TestCase):
    def decide(self, repo, tool: str, **tool_input) -> str:
        payload = json.dumps({"tool_name": tool, "tool_input": tool_input})
        out = run_py(repo, ".claude/hooks/guard.py", stdin=payload).stdout
        return (
            json.loads(out)["hookSpecificOutput"]["permissionDecision"]
            if out
            else "allow"
        )

    def test_decisions(self):
        cases = [
            ("Bash", {"command": "git push --force origin feature/x"}, "deny"),
            ("Bash", {"command": "git push -f"}, "deny"),
            ("Bash", {"command": "git push --force-with-lease origin main"}, "deny"),
            (
                "Bash",
                {"command": "git push --force-with-lease origin feature/x"},
                "ask",
            ),
            ("Bash", {"command": "rm -rf /"}, "deny"),
            ("Bash", {"command": "rm -rf ~"}, "deny"),
            ("Bash", {"command": "rm -rf build/"}, "allow"),
            ("Bash", {"command": "cat .env"}, "deny"),
            ("Bash", {"command": "cp .env.example .env.local"}, "deny"),
            ("Bash", {"command": "cat .env.example"}, "allow"),
            ("Bash", {"command": "git reset --hard HEAD~1"}, "ask"),
            ("Bash", {"command": "terraform apply -auto-approve"}, "ask"),
            ("Bash", {"command": "terraform plan"}, "allow"),
            ("Bash", {"command": "git push origin feature/x"}, "allow"),
            ("Read", {"file_path": "/repo/.env"}, "deny"),
            ("Read", {"file_path": "/repo/.env.example"}, "allow"),
            ("Edit", {"file_path": "/repo/certs/server.pem"}, "deny"),
            ("Read", {"file_path": "/repo/src/app.py"}, "allow"),
        ]
        with TempRepo() as repo:
            render.render(profile(preset="full"), repo)
            for tool, tool_input, expected in cases:
                with self.subTest(tool=tool, **tool_input):
                    self.assertEqual(self.decide(repo, tool, **tool_input), expected)

    def test_session_context_shows_in_progress_tasks(self):
        with TempRepo() as repo:
            render.render(profile(preset="full"), repo)
            tasks = repo / "docs" / "TASKS.md"
            tasks.write_text(
                tasks.read_text(encoding="utf-8")
                + "| T-02 | P1 | IN PROGRESS | 로그인 |\n",
                encoding="utf-8",
            )
            out = run_py(repo, ".claude/hooks/session_context.py").stdout
            self.assertIn("T-02 [IN PROGRESS] 로그인", out)
            self.assertIn("브랜치: main", out)


class DetectTest(unittest.TestCase):
    def test_python_and_nested_node_project(self):
        with TempRepo() as repo:
            (repo / "pyproject.toml").write_text(
                '[project]\nname="x"\n[project.optional-dependencies]\ndev=["ruff","pytest"]\n',
                encoding="utf-8",
            )
            (repo / "web").mkdir()
            (repo / "web" / "package.json").write_text(
                '{"scripts":{"build":"x","test":"y"}}', encoding="utf-8"
            )
            (repo / "web" / "package-lock.json").write_text("{}", encoding="utf-8")
            found = detect.detect(repo)
            self.assertEqual(found["stack"], ["python", "node"])
            groups = {g["name"]: g for g in found["verify_groups"]}
            self.assertIn("{python} -m pytest -q", groups["python"]["commands"])
            self.assertEqual(groups["node-web"]["paths"], ["web/**"])
            self.assertEqual(groups["node-web"]["commands"][0], "npm --prefix web ci")
            self.assertEqual(found["ci_setup"], ['python -m pip install -e ".[dev]"'])

    def test_empty_repository(self):
        with TempRepo() as repo:
            found = detect.detect(repo)
            self.assertEqual(found["stack"], [])
            self.assertTrue(found["empty"])


if __name__ == "__main__":
    unittest.main()
