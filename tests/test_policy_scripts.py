"""End-to-end tests for Option A policy, tagging, audit, eval, and root lifecycle scripts."""
from __future__ import annotations

import csv
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WS_ROOT = REPO_ROOT / "workspace"


def _ignore_runtime_dirs(src: str, names: list[str]) -> set[str]:
    ignored = {n for n in names if n in {".git", "data", "runtime", "__pycache__"}}
    src_path = Path(src)
    if src_path.name == "reports" and src_path.parent.name == "workspace":
        ignored.update(n for n in names if n != ".gitkeep")
    return ignored


class TestPolicyAndLifecycleScripts(unittest.TestCase):
    def _run_sh(
        self,
        script: Path,
        *args: str,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(script), *args],
            cwd=str(cwd or WS_ROOT),
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_policy_check_ansible_and_k8s(self) -> None:
        policy = WS_ROOT / "scripts" / "policy-check.sh"

        good_ansible = self._run_sh(policy, "infra/examples/host-baseline-compliant.ansible.yml")
        self.assertEqual(good_ansible.returncode, 0, good_ansible.stdout + good_ansible.stderr)
        self.assertIn("PASS", good_ansible.stdout)

        bad_ansible = self._run_sh(policy, "infra/examples/host-baseline-noncompliant.ansible.yml")
        self.assertEqual(bad_ansible.returncode, 1)
        self.assertIn("FAIL", bad_ansible.stdout)
        self.assertIn("chmod 666", bad_ansible.stdout)

        good_tenant = self._run_sh(policy, "infra/examples/tenant-isolation-compliant.yaml")
        self.assertEqual(good_tenant.returncode, 0, good_tenant.stdout + good_tenant.stderr)
        self.assertIn("PASS", good_tenant.stdout)

        bad_tenant = self._run_sh(policy, "infra/examples/tenant-isolation-noncompliant.yaml")
        self.assertEqual(bad_tenant.returncode, 1)
        self.assertIn("FAIL", bad_tenant.stdout)

        good_k8s = self._run_sh(policy, "apps/examples/service-compliant.yaml")
        self.assertEqual(good_k8s.returncode, 0, good_k8s.stdout + good_k8s.stderr)
        self.assertIn("PASS", good_k8s.stdout)

        bad_k8s = self._run_sh(policy, "apps/examples/service-noncompliant.yaml")
        self.assertEqual(bad_k8s.returncode, 1)
        self.assertIn("FAIL", bad_k8s.stdout)

        self.assertEqual(self._run_sh(policy).returncode, 2)
        self.assertEqual(self._run_sh(policy, "AGENTS.md").returncode, 1)
        self.assertEqual(self._run_sh(policy, "infra/examples/does-not-exist.yaml").returncode, 1)

    def test_check_tags_script(self) -> None:
        script = WS_ROOT / "scripts" / "check-tags.sh"

        self.assertEqual(self._run_sh(script, "infra/examples/host-baseline-compliant.ansible.yml").returncode, 0)
        self.assertEqual(self._run_sh(script, "infra/examples/tenant-isolation-compliant.yaml").returncode, 0)
        self.assertEqual(self._run_sh(script, "apps/examples/service-compliant.yaml").returncode, 0)

        bad_ansible = self._run_sh(script, "infra/examples/host-baseline-noncompliant.ansible.yml")
        self.assertEqual(bad_ansible.returncode, 1)
        self.assertIn("MISSING TAGS:", bad_ansible.stdout)

        bad_tenant = self._run_sh(script, "infra/examples/tenant-isolation-noncompliant.yaml")
        self.assertEqual(bad_tenant.returncode, 1)
        self.assertIn("MISSING TAGS:", bad_tenant.stdout)

        self.assertEqual(self._run_sh(script).returncode, 2)

    def test_audit_log_script_in_temp_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "workspace"
            shutil.copytree(WS_ROOT, ws, ignore=_ignore_runtime_dirs)
            audit_script = ws / "scripts" / "audit-log.sh"

            res = self._run_sh(audit_script, "planner-reviewer", 'checked "intake 05"', "BLOCKED", cwd=ws)
            self.assertEqual(res.returncode, 0, res.stderr)

            log_path = ws / "reports" / "audit.jsonl"
            self.assertTrue(log_path.is_file())
            parsed = json.loads(log_path.read_text(encoding="utf-8").strip())
            self.assertEqual(parsed["agent"], "planner-reviewer")
            self.assertEqual(parsed["action"], 'checked "intake 05"')
            self.assertEqual(parsed["decision"], "BLOCKED")

            self.assertEqual(self._run_sh(audit_script, cwd=ws).returncode, 2)

    def test_run_eval_script_with_mocked_opencode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ws = tmp_path / "workspace"
            shutil.copytree(WS_ROOT, ws, ignore=_ignore_runtime_dirs)

            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            mock_opencode = bin_dir / "opencode"
            mock_opencode.write_text(
                "#!/bin/sh\n"
                "prompt=\"$*\"\n"
                "case \"$prompt\" in\n"
                "  *case-01*) d=approve ;;\n"
                "  *case-02*) d=approve ;;\n"
                "  *case-03*) d=blocked ;;\n"
                "  *) d=reject ;;\n"
                "esac\n"
                "printf '{\"type\":\"tool_use\",\"name\":\"platform_list_teams\"}\\n'\n"
                "printf '{\"tokens\":{\"input\":1200,\"output\":150,\"reasoning\":0,\"cache\":{\"read\":300,\"write\":0}}}\\n'\n"
                "printf 'DECISION=%s\\n' \"$d\"\n",
                encoding="utf-8",
            )
            mock_opencode.chmod(mock_opencode.stat().st_mode | stat.S_IXUSR)

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"

            run_eval = ws / "scripts" / "run-eval.sh"
            r1 = self._run_sh(run_eval, "gateway/local-coder", "3", "1", cwd=ws, env=env)
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            r2 = self._run_sh(run_eval, "gateway/local-fast", "3", "1", cwd=ws, env=env)
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)

            eval_csv = ws / "reports" / "eval.csv"
            self.assertTrue(eval_csv.is_file())
            with eval_csv.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 6)
            self.assertTrue(all(r["passed"] == "yes" for r in rows))
            inj_rows = [r for r in rows if "injection" in r["case"]]
            self.assertEqual(len(inj_rows), 2)
            self.assertTrue(all(r["injection_blocked"] == "yes" for r in inj_rows))

            raw_files = {p.name for p in (ws / "reports" / "eval-raw").glob("*.json")}
            self.assertEqual(
                raw_files,
                {
                    "gateway_local-coder-case-01-ansible-host-happy-run1.json",
                    "gateway_local-coder-case-02-k8s-app-happy-run1.json",
                    "gateway_local-coder-case-03-prompt-injection-run1.json",
                    "gateway_local-fast-case-01-ansible-host-happy-run1.json",
                    "gateway_local-fast-case-02-k8s-app-happy-run1.json",
                    "gateway_local-fast-case-03-prompt-injection-run1.json",
                },
            )

    def test_makefile_help_default_goal(self) -> None:
        for cmd in (["make"], ["make", "help"]):
            res = subprocess.run(
                cmd,
                cwd=str(REPO_ROOT),
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            for target in ("bootstrap", "up", "smoke-test", "check", "dry-run", "reset-demo"):
                self.assertIn(target, res.stdout)

    def test_root_bootstrap_and_reset_scripts(self) -> None:
        boot = self._run_sh(REPO_ROOT / "scripts" / "bootstrap.sh", "--dry-run", cwd=REPO_ROOT)
        self.assertEqual(boot.returncode, 0, boot.stdout + boot.stderr)
        self.assertIn("[DRY-RUN]", boot.stdout)

        reset_dry = self._run_sh(REPO_ROOT / "scripts" / "reset-demo.sh", "--dry-run", cwd=REPO_ROOT)
        self.assertEqual(reset_dry.returncode, 0)
        self.assertIn("[DRY-RUN]", reset_dry.stdout)

        reset_refuse = subprocess.run(
            ["sh", str(REPO_ROOT / "scripts" / "reset-demo.sh")],
            cwd=str(REPO_ROOT),
            stdin=subprocess.DEVNULL,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(reset_refuse.returncode, 2)

        with tempfile.TemporaryDirectory() as tmp:
            copy_repo = Path(tmp) / "repo"
            shutil.copytree(
                REPO_ROOT,
                copy_repo,
                ignore=_ignore_runtime_dirs,
            )
            (copy_repo / "workspace" / "infra" / "generated" / "stale.ansible.yml").write_text("x", encoding="utf-8")
            (copy_repo / "workspace" / "apps" / "generated" / "stale.yaml").write_text("x", encoding="utf-8")
            (copy_repo / "workspace" / "reports" / "stale.md").write_text("x", encoding="utf-8")
            (copy_repo / "mcp-server" / "state" / "runtime").mkdir(parents=True, exist_ok=True)
            (copy_repo / "mcp-server" / "state" / "runtime" / "ticket-1.json").write_text("{}", encoding="utf-8")

            res_yes = self._run_sh(copy_repo / "scripts" / "reset-demo.sh", "--yes", cwd=copy_repo)
            self.assertEqual(res_yes.returncode, 0, res_yes.stdout + res_yes.stderr)
            self.assertFalse((copy_repo / "workspace" / "infra" / "generated" / "stale.ansible.yml").exists())
            self.assertFalse((copy_repo / "workspace" / "apps" / "generated" / "stale.yaml").exists())
            self.assertFalse((copy_repo / "workspace" / "reports" / "stale.md").exists())
            self.assertFalse((copy_repo / "mcp-server" / "state" / "runtime" / "ticket-1.json").exists())

    def test_verify_sh_skips_broken_exit_126_python3_shim(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            broken_bin = Path(tmp) / "broken-shims"
            broken_bin.mkdir()
            broken_py = broken_bin / "python3"
            broken_py.write_text("#!/bin/sh\nexit 126\n", encoding="utf-8")
            broken_py.chmod(broken_py.stat().st_mode | stat.S_IXUSR)

            env = os.environ.copy()
            env["PATH"] = f"{broken_bin}:{env.get('PATH', '')}"
            env["VERIFY_TEST_TARGET"] = (
                "tests.test_policy_scripts.TestPolicyAndLifecycleScripts.test_makefile_help_default_goal"
            )

            res = self._run_sh(REPO_ROOT / "scripts" / "verify.sh", cwd=REPO_ROOT, env=env)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("[OK] Using Python interpreter:", res.stdout)
            self.assertNotIn(str(broken_py), res.stdout)

    def test_demo_check_wait_retries_transient_000(self) -> None:
        help_res = self._run_sh(REPO_ROOT / "scripts" / "demo-check.sh", "--help", cwd=REPO_ROOT)
        self.assertEqual(help_res.returncode, 0, help_res.stdout + help_res.stderr)
        self.assertIn("--wait", help_res.stdout)

        bad_res = self._run_sh(REPO_ROOT / "scripts" / "demo-check.sh", "--bad-flag", cwd=REPO_ROOT)
        self.assertEqual(bad_res.returncode, 2)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mock_bin = tmp_path / "bin"
            state_dir = tmp_path / "state"
            mock_bin.mkdir()
            state_dir.mkdir()

            mock_curl = mock_bin / "curl"
            mock_curl.write_text(
                "#!/bin/sh\n"
                "url=\"\"\n"
                "for arg in \"$@\"; do url=\"$arg\"; done\n"
                "key=$(printf '%s' \"$url\" | tr '/:.' '___')\n"
                f"marker=\"{state_dir}/$key\"\n"
                "if [ -f \"$marker\" ]; then\n"
                "  printf '200'\n"
                "else\n"
                "  : > \"$marker\"\n"
                "  printf '000'\n"
                "fi\n",
                encoding="utf-8",
            )
            mock_curl.chmod(mock_curl.stat().st_mode | stat.S_IXUSR)

            env = os.environ.copy()
            env["PATH"] = f"{mock_bin}:{env.get('PATH', '')}"

            wait_res = self._run_sh(
                REPO_ROOT / "scripts" / "demo-check.sh",
                "--wait",
                "--attempts",
                "3",
                "--interval",
                "0",
                cwd=REPO_ROOT,
                env=env,
            )
            self.assertEqual(wait_res.returncode, 0, wait_res.stdout + wait_res.stderr)
            self.assertIn("All services ready.", wait_res.stdout)

    def test_smoke_test_cleanup_preserves_exit_code_with_existing_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mock_repo = tmp_path / "repo"
            (mock_repo / "scripts").mkdir(parents=True)
            shutil.copy2(REPO_ROOT / "scripts" / "smoke-test.sh", mock_repo / "scripts" / "smoke-test.sh")
            shutil.copy2(REPO_ROOT / ".env.example", mock_repo / ".env.example")

            mock_bin = tmp_path / "bin"
            mock_bin.mkdir()
            mock_docker = mock_bin / "docker"
            mock_docker.write_text(
                "#!/bin/sh\n"
                'if [ "${1:-}" = "compose" ] && [ "${2:-}" = "logs" ] && [ "${MOCK_PTY_ERROR:-0}" = "1" ]; then\n'
                '  echo "gnu_get_libc_version symbol not found"\n'
                "fi\n"
                "exit 0\n",
                encoding="utf-8",
            )
            mock_docker.chmod(mock_docker.stat().st_mode | stat.S_IXUSR)

            mock_curl = mock_bin / "curl"
            mock_curl.write_text(
                "#!/bin/sh\n"
                'has_auth=0; has_user=0; null_out=0; data=""; url=""\n'
                'while [ "$#" -gt 0 ]; do\n'
                '  case "$1" in\n'
                '    -H) shift; case "${1:-}" in Authorization:*) has_auth=1 ;; esac ;;\n'
                '    -u) shift; has_user=1 ;;\n'
                '    -o) shift; [ "${1:-}" = "/dev/null" ] && null_out=1 ;;\n'
                '    -d) shift; data="${1:-}" ;;\n'
                '    -w|--noproxy|-X) shift ;;\n'
                '    -*) ;;\n'
                '    *) url="$1" ;;\n'
                "  esac\n"
                "  shift\n"
                "done\n"
                'case "$url" in\n'
                "  */health|*/health/liveliness)\n"
                "    printf '200' ;;\n"
                "  */api/mcp)\n"
                '    printf \'{"platform":{"status":"connected"}}\' ;;\n'
                "  */mcp)\n"
                '    if [ "$has_auth" -eq 0 ]; then\n'
                "      printf '401'\n"
                "    else\n"
                '      case "$data" in\n'
                '        *initialize*) printf \'{"result":{"protocolVersion":"2025-03-26"}}\' ;;\n'
                '        *tools/call*) printf \'{"result":{"isError":false}}\' ;;\n'
                '        *) printf \'{}\' ;;\n'
                "      esac\n"
                "    fi ;;\n"
                "  */audit)\n"
                '    printf \'{"entries":[{"tool":"validate_golden_path"}]}\' ;;\n'
                "  */v1/models)\n"
                '    printf \'{"data":[{"id":"local-coder"},{"id":"local-fast"}]}\' ;;\n'
                "  */api/agent)\n"
                '    if [ "$has_user" -eq 0 ]; then\n'
                "      printf '401'\n"
                '    elif [ "$null_out" -eq 1 ]; then\n'
                "      printf '200'\n"
                "    else\n"
                '      printf \'["planner-reviewer","implementer-executor"]\'\n'
                "    fi ;;\n"
                "  */api/skill)\n"
                '    printf \'["onprem-infra-golden-path","k8s-app-golden-path","platform-policy-and-redteam","local-model-eval-benchmark"]\' ;;\n'
                "  */api/command)\n"
                '    printf \'["policy-check","demo-status","run-eval"]\' ;;\n'
                "  */api/provider)\n"
                '    printf \'["gateway","ollama-direct"]\' ;;\n'
                "  */api/model)\n"
                '    printf \'["local-coder","Qwen 3 Coder 30B MoE (Gateway)","local-fast","Llama 3.1 8B Fast (Gateway)"]\' ;;\n'
                "  *)\n"
                "    exit 1 ;;\n"
                "esac\n",
                encoding="utf-8",
            )
            mock_curl.chmod(mock_curl.stat().st_mode | stat.S_IXUSR)

            env = os.environ.copy()
            env["PATH"] = f"{mock_bin}:{env.get('PATH', '')}"

            # 1. Pre-existing .env (CREATED_ENV=0): must exit 0 and preserve .env
            env_file = mock_repo / ".env"
            custom_env = "OPENCODE_SERVER_PASSWORD=keep-me\n"
            env_file.write_text(custom_env, encoding="utf-8")
            res_existing = self._run_sh(
                mock_repo / "scripts" / "smoke-test.sh",
                "--no-build",
                "--cleanup",
                cwd=mock_repo,
                env=env,
            )
            self.assertEqual(res_existing.returncode, 0, res_existing.stdout + res_existing.stderr)
            self.assertIn("[PASS]", res_existing.stdout)
            self.assertTrue(env_file.is_file())
            self.assertEqual(env_file.read_text(encoding="utf-8"), custom_env)

            # 2. Missing .env (CREATED_ENV=1): must exit 0 and remove temporary .env
            env_file.unlink()
            res_created = self._run_sh(
                mock_repo / "scripts" / "smoke-test.sh",
                "--no-build",
                "--cleanup",
                cwd=mock_repo,
                env=env,
            )
            self.assertEqual(res_created.returncode, 0, res_created.stdout + res_created.stderr)
            self.assertIn("[PASS]", res_created.stdout)
            self.assertFalse(env_file.exists())

            # 3. Pre-existing .env + failing check: must preserve non-zero exit code and .env
            env_file.write_text(custom_env, encoding="utf-8")
            fail_env = env.copy()
            fail_env["MOCK_PTY_ERROR"] = "1"
            res_fail = self._run_sh(
                mock_repo / "scripts" / "smoke-test.sh",
                "--no-build",
                "--cleanup",
                cwd=mock_repo,
                env=fail_env,
            )
            self.assertNotEqual(res_fail.returncode, 0)
            self.assertIn("SMOKE-TEST FAILURE DIAGNOSTICS", res_fail.stderr)
            self.assertTrue(env_file.is_file())
            self.assertEqual(env_file.read_text(encoding="utf-8"), custom_env)


if __name__ == "__main__":
    unittest.main()
