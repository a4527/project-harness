"""render.py: 프리셋별 생성 결과, 재실행 안전성, 사람이 고친 내용 보존."""

from __future__ import annotations

import re
import unittest

from helpers import TempRepo, actions, git, profile, render, run_py

LEFTOVER_RE = re.compile(r"(?<!\$)\{\{[#/]?\w")


class PresetTest(unittest.TestCase):
    def test_small_preset_keeps_docs_minimal(self):
        modules = render.resolve_modules({"preset": "small"})
        self.assertEqual(modules, ["core", "githooks", "verify", "tasks", "decisions"])

    def test_doc_lint_is_added_when_three_or_more_doc_modules(self):
        modules = render.resolve_modules({"preset": "small", "add": ["product"]})
        self.assertIn("doc-lint", modules)

    def test_doc_lint_can_be_removed_explicitly(self):
        modules = render.resolve_modules({"preset": "service", "remove": ["doc-lint"]})
        self.assertNotIn("doc-lint", modules)

    def test_requires_pulls_in_dependencies(self):
        modules = render.resolve_modules(
            {"preset": "small", "remove": ["decisions"], "add": ["adr"]}
        )
        self.assertIn("decisions", modules)

    def test_unknown_module_is_rejected(self):
        with self.assertRaises(SystemExit):
            render.resolve_modules({"preset": "small", "add": ["nope"]})


class GeneratedOutputTest(unittest.TestCase):
    def test_every_preset_renders_without_leftover_template_syntax(self):
        for preset in ("small", "service", "full"):
            with self.subTest(preset=preset), TempRepo() as repo:
                render.render(profile(preset=preset), repo)
                for path in repo.rglob("*"):
                    if path.is_file() and ".git" not in path.parts:
                        text = path.read_text(encoding="utf-8")
                        self.assertIsNone(
                            LEFTOVER_RE.search(text),
                            f"{path.relative_to(repo)}에 템플릿 문법이 남음",
                        )

    def test_generated_docs_pass_their_own_lint(self):
        for preset in ("service", "full"):
            with self.subTest(preset=preset), TempRepo() as repo:
                render.render(profile(preset=preset), repo)
                result = run_py(repo, "scripts/check_docs.py")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_doc_map_only_mentions_selected_modules(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("docs/TASKS.md", agents)
            for absent in (
                "PRD.md",
                "DESIGN.md",
                "PROGRESS.md",
                "RUNBOOK.md",
                "adr/",
                "PR은 템플릿",
            ):
                self.assertNotIn(absent, agents)
            self.assertFalse((repo / "docs" / "PRD.md").exists())

    def test_claude_md_imports_agents_md(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            self.assertTrue(
                (repo / "CLAUDE.md")
                .read_text(encoding="utf-8")
                .startswith("@AGENTS.md")
            )

    def test_conditional_files_follow_flags(self):
        with TempRepo() as repo:
            render.render(
                profile(
                    preset="service",
                    public=False,
                    design_api=False,
                    design_data=False,
                    product_flows=False,
                ),
                repo,
            )
            self.assertFalse((repo / "SECURITY.md").exists())
            self.assertFalse((repo / "docs" / "design" / "API.md").exists())
            self.assertNotIn(
                "design/", (repo / "docs" / "DESIGN.md").read_text(encoding="utf-8")
            )
            self.assertFalse((repo / "docs" / "product" / "USE_CASES.md").exists())
            prd = (repo / "docs" / "PRD.md").read_text(encoding="utf-8")
            self.assertNotIn("USE_CASES", prd)
            self.assertNotIn("{{", prd)
            self.assertNotIn(
                "USE_CASES", (repo / "AGENTS.md").read_text(encoding="utf-8")
            )

    def test_product_flows_adds_use_case_doc(self):
        with TempRepo() as repo:
            render.render(profile(preset="service"), repo)
            use_cases = repo / "docs" / "product" / "USE_CASES.md"
            self.assertTrue(use_cases.exists())
            prd = (repo / "docs" / "PRD.md").read_text(encoding="utf-8")
            self.assertIn("(product/USE_CASES.md)", prd)
            self.assertIn("| 유스케이스 |", prd)
            self.assertNotIn("{{", prd)
            self.assertIn(
                "docs/product/USE_CASES.md",
                (repo / "AGENTS.md").read_text(encoding="utf-8"),
            )

    def test_product_flows_reaches_existing_setup(self):
        """이미 PRD가 있는 저장소도 플래그를 켜고 다시 렌더하면 문서가 추가된다."""
        with TempRepo() as repo:
            render.render(profile(preset="service", product_flows=False), repo)
            prd = repo / "docs" / "PRD.md"
            before = prd.read_bytes()
            render.render(profile(preset="service"), repo)
            self.assertTrue((repo / "docs" / "product" / "USE_CASES.md").exists())
            self.assertEqual(prd.read_bytes(), before)

    def test_hooks_and_scripts_are_executable(self):
        with TempRepo() as repo:
            render.render(profile(preset="full"), repo)
            for rel in (
                ".githooks/pre-commit",
                ".githooks/commit-msg",
                "scripts/verify.py",
                ".claude/hooks/guard.py",
            ):
                self.assertTrue((repo / rel).stat().st_mode & 0o111, rel)

    def test_wrapup_skill_is_shared_by_claude_and_codex(self):
        with TempRepo() as repo:
            render.render(profile(preset="full"), repo)
            codex = repo / ".agents" / "skills" / "wrapup" / "SKILL.md"
            claude = repo / ".claude" / "skills" / "wrapup" / "SKILL.md"
            self.assertTrue(codex.exists())
            self.assertEqual(
                claude.read_text(encoding="utf-8"), codex.read_text(encoding="utf-8")
            )

    def test_manifest_has_no_key_value_hashes(self):
        """`"경로": "해시"` 형식은 Gitleaks generic-api-key 오탐을 낸다."""
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            manifest = (repo / ".harness" / "manifest.json").read_text(encoding="utf-8")
            self.assertIsNone(re.search(r'"[^"]+":\s*"[0-9a-f]{64}"', manifest))


class RerunTest(unittest.TestCase):
    def test_second_run_changes_nothing(self):
        with TempRepo() as repo:
            render.render(profile(preset="full"), repo)
            report = actions(render.render(profile(preset="full"), repo))
            changed = {d: a for d, a in report.items() if a not in ("유지", "기록")}
            self.assertEqual(changed, {})

    def test_user_text_outside_regions_survives_module_addition(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            agents = repo / "AGENTS.md"
            agents.write_text(
                agents.read_text(encoding="utf-8").replace(
                    "## 환경 함정", "## 환경 함정\n\n- 사람이 쓴 함정"
                ),
                encoding="utf-8",
            )
            render.render(profile(preset="small", add=["adr", "product"]), repo)
            text = agents.read_text(encoding="utf-8")
            self.assertIn("- 사람이 쓴 함정", text)
            self.assertIn("docs/PRD.md", text)
            self.assertIn("docs/adr/", text)

    def test_seed_documents_are_never_overwritten(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            tasks = repo / "docs" / "TASKS.md"
            tasks.write_text("# 내 작업\n", encoding="utf-8")
            render.render(profile(preset="small"), repo)
            self.assertEqual(tasks.read_text(encoding="utf-8"), "# 내 작업\n")

    def test_untouched_tool_is_upgraded_but_edited_tool_is_skipped(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            verify = repo / "scripts" / "verify.py"
            new = repo / "scripts" / "new.py"
            new.write_text(
                new.read_text(encoding="utf-8") + "\n# 사람이 고침\n", encoding="utf-8"
            )
            # 하네스가 새 버전을 낸 상황을 흉내 낸다: 기록된 해시는 그대로, 내용만 옛 버전처럼 바꾼다.
            render.render(profile(preset="small", default_branch="trunk"), repo)
            self.assertIn("origin/trunk", verify.read_text(encoding="utf-8"))
            self.assertIn("# 사람이 고침", new.read_text(encoding="utf-8"))

    def test_gitignore_ignores_env_and_keeps_existing_lines(self):
        with TempRepo() as repo:
            (repo / ".gitignore").write_text("dist/\n.env\n", encoding="utf-8")
            render.render(profile(preset="small", stack=["python", "node"]), repo)
            text = (repo / ".gitignore").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("dist/\n.env\n"))
            self.assertEqual(text.count(".env\n"), 1)
            for line in (
                ".env.*",
                "!.env.example",
                ".tools/",
                "__pycache__/",
                "node_modules/",
            ):
                self.assertIn(line, text.splitlines())
            for name in (".env", ".env.local", ".tools/gitleaks"):
                self.assertEqual(
                    git(repo, "check-ignore", "-q", name).returncode, 0, name
                )
            self.assertNotEqual(
                git(repo, "check-ignore", "-q", ".env.example").returncode, 0
            )
            report = actions(
                render.render(profile(preset="small", stack=["python", "node"]), repo)
            )
            self.assertEqual(report[".gitignore"], "유지")

    def test_force_tools_overwrites_edited_tool(self):
        with TempRepo() as repo:
            render.render(profile(preset="small"), repo)
            new = repo / "scripts" / "new.py"
            new.write_text("# 사람이 고침\n", encoding="utf-8")
            render.render(profile(preset="small"), repo, force_tools=True)
            self.assertNotIn("# 사람이 고침", new.read_text(encoding="utf-8"))

    def test_dry_run_writes_nothing(self):
        with TempRepo() as repo:
            report = render.render(profile(preset="service"), repo, dry_run=True)
            self.assertTrue(report)
            self.assertEqual([p.name for p in repo.iterdir()], [".git"])


class SelfHostTest(unittest.TestCase):
    """이 저장소도 하네스로 설정돼 있다. 템플릿을 고치면 다시 렌더링해 생성물을 맞춘다."""

    def test_repository_is_in_sync_with_templates(self):
        import json

        from helpers import ROOT

        saved = json.loads(
            (ROOT / ".harness" / "profile.json").read_text(encoding="utf-8")
        )
        saved.pop("modules", None)
        saved.pop("harness_version", None)
        report = render.render(saved, ROOT, dry_run=True)
        stale = [(a, d, n) for a, d, n in report if a not in ("유지", "기록")]
        self.assertEqual(
            stale,
            [],
            "render.py --profile .harness/profile.json --target . 를 실행한다",
        )


class TemplateEngineTest(unittest.TestCase):
    def test_nested_if_and_else(self):
        text = "{{#if a}}A{{#if b}}B{{/if}}{{else}}N{{/if}}"
        self.assertEqual(render.render_text(text, {"a": True, "b": True}, {}), "AB")
        self.assertEqual(render.render_text(text, {"a": True}, {}), "A")
        self.assertEqual(render.render_text(text, {}, {}), "N")

    def test_negation(self):
        self.assertEqual(render.render_text("{{#if !x}}no{{/if}}", {}, {}), "no")

    def test_unknown_variable_fails_loudly(self):
        with self.assertRaises(KeyError):
            render.render_text("{{missing}}", {}, {})

    def test_github_actions_expressions_are_left_alone(self):
        text = "${{ github.event.pull_request.base.sha }}"
        self.assertEqual(render.render_text(text, {}, {}), text)


if __name__ == "__main__":
    unittest.main()
