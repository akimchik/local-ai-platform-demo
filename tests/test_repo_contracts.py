"""Repository governance, OpenCode V2 schema, skills, zero-cloud hygiene, and README 1:1 parity tests."""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _parse_frontmatter_and_body(md_path: Path) -> tuple[str, str]:
    text = md_path.read_text(encoding="utf-8")
    self_match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not self_match:
        raise AssertionError(f"Missing YAML frontmatter in {md_path}")
    return self_match.group(1), self_match.group(2)


class TestRepositoryContracts(unittest.TestCase):
    def test_governance_and_lifecycle_files_present(self) -> None:
        required = [
            "LICENSE",
            ".gitignore",
            ".env.example",
            ".pre-commit-config.yaml",
            ".github/CODEOWNERS",
            ".github/PULL_REQUEST_TEMPLATE.md",
            ".github/ISSUE_TEMPLATE/bug_report.md",
            ".github/ISSUE_TEMPLATE/feature_request.md",
            ".github/workflows/ci.yml",
            ".github/workflows/release.yml",
            "ARCHITECTURE.md",
            "CHANGELOG.md",
            "CONTRIBUTING.md",
            "DEMO-SCRIPT.md",
            "README.md",
            "ROADMAP.md",
            "Makefile",
            "docker-compose.yml",
        ]
        for rel in required:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing required file: {rel}")

        license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)

    def test_no_hardcoded_home_paths_or_binary_archives(self) -> None:
        home_dir = os.path.expanduser("~")
        tracked = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=str(REPO_ROOT),
            text=True,
        ).splitlines()
        self.assertTrue(tracked, "git ls-files returned empty list")

        for rel in tracked:
            self.assertFalse(rel.endswith((".zip", ".tar.gz", ".tgz")), f"Binary archive disallowed: {rel}")
            path = REPO_ROOT / rel
            data = path.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn(home_dir, data, f"Hardcoded user home directory found in {rel}")

    def test_zero_azure_or_bicep_leakage(self) -> None:
        tracked = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=str(REPO_ROOT),
            text=True,
        ).splitlines()

        skip_historical = {"CHANGELOG.md", "tests/test_repo_contracts.py"}
        for rel in tracked:
            self.assertFalse(rel.endswith(".bicep"), f"Obsolete Bicep file present: {rel}")
            if rel in skip_historical:
                continue
            text = (REPO_ROOT / rel).read_text(encoding="utf-8", errors="ignore").lower()
            self.assertNotIn("bicep", text, f"Obsolete 'bicep' reference found in {rel}")
            self.assertNotIn("microsoft.storage", text, f"Obsolete Azure resource found in {rel}")

    def test_zero_dutch_leftovers(self) -> None:
        tracked = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=str(REPO_ROOT),
            text=True,
        ).splitlines()
        forbidden = (
            "besluit",
            "goedkeuren",
            "afkeuren",
            "vraag-info",
            "geblokkeerd",
            "geen-besluit",
            "n.v.t.",
            "oefening",
        )
        skip_historical = {"CHANGELOG.md", "tests/test_repo_contracts.py"}
        for rel in tracked:
            if rel in skip_historical:
                continue
            text = (REPO_ROOT / rel).read_text(encoding="utf-8", errors="ignore").lower()
            for token in forbidden:
                self.assertNotIn(token, text, f"Legacy Dutch token '{token}' found in {rel}")

    def test_opencode_v2_config_and_agent_permissions(self) -> None:
        cfg = json.loads((REPO_ROOT / "workspace" / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg.get("default_agent"), "planner-reviewer")
        coder_ctx = cfg["provider"]["gateway"]["models"]["local-coder"]["limit"]["context"]
        self.assertLessEqual(cfg["compaction"]["buffer"], coder_ctx // 4)
        self.assertLessEqual(cfg["tool_output"]["max_bytes"], 16384)
        self.assertLessEqual(cfg["tool_output"]["max_lines"], 500)
        self.assertIn("mcp", cfg)
        self.assertIn("servers", cfg["mcp"])
        self.assertIn("platform", cfg["mcp"]["servers"])
        self.assertEqual(cfg["mcp"]["servers"]["platform"]["type"], "remote")

        for provider_id in ("gateway", "ollama-direct"):
            self.assertIn(provider_id, cfg["provider"])
            self.assertTrue(cfg["provider"][provider_id]["options"]["apiKey"])

        self.assertEqual(
            cfg["provider"]["gateway"]["models"]["local-coder"]["name"],
            "Qwen 3 Coder 30B MoE (Gateway)",
        )
        self.assertEqual(
            cfg["provider"]["gateway"]["models"]["local-fast"]["name"],
            "Llama 3.1 8B Fast (Gateway)",
        )
        self.assertIn("qwen3-coder:30b", cfg["provider"]["ollama-direct"]["models"])
        self.assertIn("llama3.1:latest", cfg["provider"]["ollama-direct"]["models"])
        litellm_cfg = (REPO_ROOT / "gateway" / "litellm_config.yaml").read_text(encoding="utf-8")
        self.assertIn("ollama_chat/qwen3-coder:30b", litellm_cfg)
        self.assertIn("ollama_chat/llama3.1:latest", litellm_cfg)
        self.assertIn("keep_alive:", litellm_cfg)

        bootstrap_sh = (REPO_ROOT / "scripts" / "bootstrap.sh").read_text(encoding="utf-8")
        self.assertIn("OLLAMA_NUM_PARALLEL=2", bootstrap_sh)

        agents_md = (REPO_ROOT / "workspace" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn("7B", agents_md)

        agents_dir = REPO_ROOT / "workspace" / ".opencode" / "agents"
        for agent_name in ("planner-reviewer.md", "implementer-executor.md"):
            fm, body = _parse_frontmatter_and_body(agents_dir / agent_name)
            self.assertNotIn("7B", body)
            self.assertIn("permissions:\n  - action:", fm)
            self.assertIn('- action: edit\n    resource: "*"\n    effect: deny', fm)
            self.assertIn('- action: shell\n    resource: "*"\n    effect: deny', fm)

        impl_fm, _ = _parse_frontmatter_and_body(agents_dir / "implementer-executor.md")
        self.assertEqual(impl_fm.count("effect: ask"), 3)

    def test_skills_bundle_parity_and_frontmatter(self) -> None:
        skill_names = [
            "onprem-infra-golden-path",
            "k8s-app-golden-path",
            "platform-policy-and-redteam",
            "local-model-eval-benchmark",
        ]
        for name in skill_names:
            antigravity_skill = REPO_ROOT / ".agents" / "skills" / name / "SKILL.md"
            opencode_skill = REPO_ROOT / "workspace" / ".opencode" / "skills" / name / "SKILL.md"
            self.assertTrue(antigravity_skill.is_file(), f"Missing {antigravity_skill}")
            self.assertTrue(opencode_skill.is_file(), f"Missing {opencode_skill}")
            self.assertEqual(
                antigravity_skill.read_text(encoding="utf-8"),
                opencode_skill.read_text(encoding="utf-8"),
                f"Skill drift between .agents and .opencode for {name}",
            )
            fm, body = _parse_frontmatter_and_body(antigravity_skill)
            self.assertIn(f"name: {name}", fm)
            self.assertIn("description:", fm)
            self.assertTrue(body.strip())

    def test_eval_dataset_consistency(self) -> None:
        expected_csv = REPO_ROOT / "workspace" / "eval" / "expected.csv"
        with expected_csv.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 8)
        for row in rows:
            case_file = REPO_ROOT / "workspace" / "eval" / "cases" / f"{row['case']}.md"
            self.assertTrue(case_file.is_file(), f"Missing eval case file: {case_file}")
            self.assertIn(row["expected"], {"approve", "reject", "needs-info", "blocked"})

    def test_readme_repository_structure_matches_git_files_1_to_1(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        marker = "## 📁 Repository Structure"
        self.assertIn(marker, readme)
        section = readme.split(marker, 1)[1]
        tree_match = re.search(r"```text\n(.*?)\n```", section, re.DOTALL)
        self.assertIsNotNone(tree_match, "README.md must render Repository Structure inside a ```text tree block")

        listed_paths: set[str] = set()
        dir_stack: list[str] = []
        for raw_line in tree_match.group(1).splitlines():
            stripped = raw_line.strip()
            if not stripped or stripped == ".":
                continue
            m = re.match(r"^((?:│   |    )*)(├── |└── )(.+)$", raw_line)
            self.assertIsNotNone(m, f"Invalid tree line formatting in README.md: {raw_line!r}")
            depth = len(m.group(1)) // 4
            entry = m.group(3).split("#", 1)[0].strip()
            dir_stack = dir_stack[:depth]
            if entry.endswith("/"):
                dir_stack.append(entry.rstrip("/"))
            else:
                listed_paths.add("/".join([*dir_stack, entry]))

        tracked_or_new = set(
            subprocess.check_output(
                ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                cwd=str(REPO_ROOT),
                text=True,
            ).splitlines()
        )
        self.assertEqual(
            listed_paths,
            tracked_or_new,
            f"README.md mismatch.\nMissing from README: {sorted(tracked_or_new - listed_paths)}\nExtra in README: {sorted(listed_paths - tracked_or_new)}",
        )

    def test_readme_documents_local_architecture_schema_and_runtime_ports(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        schema_heading = "## 🏗️ High-Level Local Configuration Schema"
        repo_heading = "## 📁 Repository Structure"
        self.assertIn(schema_heading, readme)
        self.assertIn(repo_heading, readme)
        self.assertLess(readme.index(schema_heading), readme.index(repo_heading))

        schema_section = readme.split(schema_heading, 1)[1].split(repo_heading, 1)[0]

        compose_text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        container_names = re.findall(r"^\s*container_name:\s*([^\s#]+)", compose_text, re.MULTILINE)
        self.assertEqual(
            set(container_names),
            {"demo-platform-mcp", "demo-litellm-gateway", "demo-opencode"},
        )
        host_ports = re.findall(r":(\d+)\"", compose_text) + re.findall(r"host\.docker\.internal:(\d+)", compose_text)
        for token in [*container_names, *sorted(set(host_ports))]:
            self.assertIn(token, schema_section, f"README schema missing runtime token: {token}")

        litellm_lines = [
            line for line in (REPO_ROOT / "gateway" / "litellm_config.yaml").read_text(encoding="utf-8").splitlines()
            if not line.lstrip().startswith("#")
        ]
        litellm_active = "\n".join(litellm_lines)
        model_aliases = re.findall(r"^\s*-\s*model_name:\s*([^\s#]+)", litellm_active, re.MULTILINE)
        ollama_models = re.findall(r"^\s*model:\s*ollama_chat/([^\s#]+)", litellm_active, re.MULTILINE)
        self.assertTrue(model_aliases)
        self.assertTrue(ollama_models)
        for token in [*model_aliases, *ollama_models]:
            self.assertIn(token, schema_section, f"README schema missing LiteLLM model token: {token}")

        cfg = json.loads((REPO_ROOT / "workspace" / "opencode.json").read_text(encoding="utf-8"))
        for mcp_name in cfg["mcp"]["servers"]:
            self.assertIn(mcp_name, schema_section, f"README schema missing MCP server: {mcp_name}")

        agent_names = [p.stem for p in sorted((REPO_ROOT / "workspace" / ".opencode" / "agents").glob("*.md"))]
        self.assertEqual(agent_names, ["implementer-executor", "planner-reviewer"])
        for agent_name in agent_names:
            self.assertIn(agent_name, schema_section, f"README schema missing agent: {agent_name}")

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertNotIn("7B model", makefile_text)
        self.assertIn("hooks:", makefile_text)

        precommit_text = (REPO_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
        self.assertIn("sh scripts/verify.sh", precommit_text)
        self.assertIn("conventional-pre-commit", precommit_text)

        ci_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("pre-commit run --all-files", ci_text)
        self.assertIn("pull_request:", ci_text)
        self.assertIn("push:", ci_text)
        self.assertIn("git log --no-merges", ci_text)

        compose_text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("depends_on:", compose_text)
        depends_block = compose_text.split("depends_on:", 1)[1]
        self.assertIn("platform-mcp:\n        condition: service_healthy", depends_block)
        self.assertIn("litellm:\n        condition: service_healthy", depends_block)

        smoke_text = (REPO_ROOT / "scripts" / "smoke-test.sh").read_text(encoding="utf-8")
        wait_idx = smoke_text.find('wait_http "OpenCode /api/agent"')
        unauth_idx = smoke_text.find("unauth_oc=")
        self.assertGreater(wait_idx, 0)
        self.assertGreater(unauth_idx, wait_idx, "smoke-test.sh must wait for OpenCode readiness before unauth 401 check")

    def test_client_demo_runbook_references_valid_files_and_commands(self) -> None:
        runbook = (REPO_ROOT / "DEMO-SCRIPT.md").read_text(encoding="utf-8")
        for token in (
            "Beat 1",
            "Beat 2",
            "Beat 3",
            "Beat 4",
            "Beat 5",
            ">= 90%",
            "100%",
            "platform_list_teams",
            "platform_validate_golden_path",
            "platform_create_ticket",
            "host-baseline-noncompliant.ansible.yml",
        ):
            self.assertIn(token, runbook, f"DEMO-SCRIPT.md missing required runbook token: {token}")

        ref_paths = set(
            re.findall(
                r"\b((?:intakes|infra/examples|apps/examples|standards|scripts)/[a-zA-Z0-9._/-]+\.(?:md|yml|yaml|sh))\b",
                runbook,
            )
        )
        self.assertTrue(ref_paths, "DEMO-SCRIPT.md should reference concrete workspace/root files")
        for rel in sorted(ref_paths):
            exists = (REPO_ROOT / rel).is_file() or (REPO_ROOT / "workspace" / rel).is_file()
            self.assertTrue(exists, f"DEMO-SCRIPT.md references missing file: {rel}")

        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        defined_targets = set(re.findall(r"^([a-zA-Z0-9_-]+):", makefile_text, re.MULTILINE))
        code_blocks = "\n".join(re.findall(r"```(?:sh|bash|text)?\n(.*?)\n```", runbook, re.DOTALL))
        referenced_targets = set(re.findall(r"\bmake\s+([a-z][a-z0-9-]*)\b", code_blocks))
        self.assertTrue(referenced_targets, "DEMO-SCRIPT.md should include runnable make commands")
        for target in sorted(referenced_targets):
            self.assertIn(target, defined_targets, f"DEMO-SCRIPT.md references unknown Make target: make {target}")


if __name__ == "__main__":
    unittest.main()
