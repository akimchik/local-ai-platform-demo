# Local AI Platform Demo (On-Premise Option A)

A turnkey, 100% local **dual-agent AI coding and on-premise governance demo** built for
platform and application engineers on standard laptop hardware (tested for 24 GB Apple
Silicon M4 Pro without model swapping or external infrastructure).

> Zero public-cloud APIs or IaC providers are required. Everything runs locally using
> **Ansible host hardening**, **Kubernetes tenant isolation**, and **hardened K8s
> application workloads**.

## Quickstart (2 Commands)

> If cloning before PR #2 merges into `main`, switch to the active branch first (`git checkout "feat/local-ai-platform-demo-(1)"`). Run `make` or `make help` anytime to see every target.

```sh
cd local-ai-platform-demo
make help        # Lists all documented targets
make bootstrap   # Creates .env, starts Ollama (16k ctx, Flash Attn), pulls qwen3-coder:30b
make up          # Builds & starts OpenCode (:4011), LiteLLM (:4000), Platform MCP (:8080)
```

Open `http://localhost:4011` in a clean/Incognito browser window (`opencode` / password in `.env`), select `/workspace`, toggle **`Qwen 3 Coder 30B MoE (Gateway)`** (or **`Llama 3.1 8B Fast (Gateway)`** on 16–24 GB hosts) ON under **Settings -> Models**, enable **Settings -> Advanced -> Show agent**, and follow [DEMO-SCRIPT.md](./DEMO-SCRIPT.md).

---

## Tech Stack & Components

| Layer | Technology Used | Details |
| --- | --- | --- |
| **Local Inference** | Ollama (`qwen3-coder:30b` MoE, `llama3.1:latest` fallback) | `30B-A3B` MoE activates only 3.3B params/token for 30B coding quality + native `tool_calls` at `~29 tok/s` on 32 GB+ Macs (use 3-bit quant or `llama3.1:latest` 4.9 GB fallback on 16–24 GB hosts). |
| **Model Gateway** | LiteLLM Proxy (`gateway/litellm_config.yaml`) | Exposes `gateway/local-coder` and `gateway/local-fast`; swap to enterprise `vLLM` or internal endpoints with 1 env var. |
| **Agent Runtime** | OpenCode 2.0.0 (`docker/Dockerfile.pty` + `pty-shim.c`) | Web UI + headless `opencode run` CLI with glibc PTY shim on Alpine and `mcp.servers` integration. |
| **Tool Sidecar** | Python 3 Stdlib MCP Server (`mcp-server/mcp_core.py`) | Zero-dependency Streamable HTTP JSON-RPC 2.0 server (`list_teams`, `list_resources`, `get_tags`, `validate_golden_path`, `trigger_pipeline_dry_run`, `create_ticket`), Bearer auth, `429` rate limit, path-traversal guard, and immutable `calls.jsonl`. |
| **Dual Agents** | `planner-reviewer` & `implementer-executor` | Ordered YAML-list V2 `permissions:`, deny-before-allow boundaries, and `effect: ask` human approval on code writes & tickets. |
| **Policy & Eval Scripts** | POSIX `sh` (`policy-check.sh`, `check-tags.sh`, `audit-log.sh`, `run-eval.sh`) | Validates on-prem Ansible (`ansible-playbook --syntax-check` + FQCN/security checks), Kubernetes tenant isolation, and Kubernetes app workloads; benchmarks models across 8 cases without overwriting raw JSON logs. |

See [ARCHITECTURE.md](./ARCHITECTURE.md) for diagrams, security threat modeling, and
single-Mac self-hosting / offline project management guidance (e.g. pairing with a
local **Forgejo / Gitea** container on `demo_net`).

---

## Bundled Skills

Both **OpenCode** (`workspace/.opencode/skills/`) and **Antigravity** (`.agents/skills/`)
include four reusable skills:

1. `onprem-infra-golden-path` — Hardened Ansible playbooks (`ansible.builtin.*`, guarded `become`, zero `chmod 666`) + Kubernetes multi-tenant isolation (`Namespace` + `ResourceQuota` + default-deny `NetworkPolicy`).
2. `k8s-app-golden-path` — Hardened Kubernetes `Deployment` + `ClusterIP` `Service` golden path pulling from an internal registry.
3. `platform-policy-and-redteam` — Permission boundaries, `effect: ask` approvals, and prompt-injection verification.
4. `local-model-eval-benchmark` — 8-case model benchmark comparing accuracy, latency, and injection defense.

---

## Testing Pipelines & Application Lifecycle

- **Offline Verification (`make check`):** Runs `sh -n` across all shell scripts, executes native `ansible-playbook --syntax-check` on compliant playbooks, and runs the `tests/` suite covering MCP HTTP/JSON-RPC behavior (`401`/`403`/`404`/`429`), Ansible & Kubernetes `policy-check.sh`, `check-tags.sh`, `audit-log.sh`, `run-eval.sh` (mocked `opencode` CLI), agent/skill contracts, zero Azure/cloud leakage, zero hardcoded home paths, and 1:1 `README.md` parity.
- **Preflight & Live Container Smoke Test (`make dry-run` & `make smoke-test`):** `make dry-run` verifies `bootstrap.sh --dry-run` and `reset-demo.sh --dry-run` with zero side effects; `make smoke-test` builds the real Docker images, boots Platform MCP, LiteLLM, and OpenCode, and tests live HTTP, JSON-RPC MCP, LiteLLM `/v1/models`, and OpenCode agent/skill/command discovery.
- **CI & SemVer Release Pipelines:** `.github/workflows/ci.yml` runs Ubuntu verification (`ansible-core` + `make check` + `make dry-run`), live Docker container smoke tests (`make smoke-test`), and `macos-latest` verification on every push/PR; `.github/workflows/release.yml` validates gates and publishes releases on `v*.*.*` tags.
- **Lifecycle Workflow:** Tracked in [ROADMAP.md](./ROADMAP.md), [CHANGELOG.md](./CHANGELOG.md), and [CONTRIBUTING.md](./CONTRIBUTING.md) (`Issue -> Plan Comment -> Versioned Branch -> make check -> PR -> Release Tag`).

---

## License

Released under the [MIT License](./LICENSE).

---

## Repository Structure

Every tracked file in Git matches this directory index 1:1:

- `.agents/skills/k8s-app-golden-path/SKILL.md`
- `.agents/skills/local-model-eval-benchmark/SKILL.md`
- `.agents/skills/onprem-infra-golden-path/SKILL.md`
- `.agents/skills/platform-policy-and-redteam/SKILL.md`
- `.env.example`
- `.github/CODEOWNERS`
- `.github/ISSUE_TEMPLATE/bug_report.md`
- `.github/ISSUE_TEMPLATE/feature_request.md`
- `.github/PULL_REQUEST_TEMPLATE.md`
- `.github/workflows/ci.yml`
- `.github/workflows/release.yml`
- `.gitignore`
- `ARCHITECTURE.md`
- `CHANGELOG.md`
- `CONTRIBUTING.md`
- `DEMO-SCRIPT.md`
- `LICENSE`
- `Makefile`
- `README.md`
- `ROADMAP.md`
- `docker-compose.yml`
- `docker/Dockerfile.pty`
- `docker/pty-shim.c`
- `gateway/litellm_config.yaml`
- `mcp-server/Dockerfile`
- `mcp-server/mcp_core.py`
- `mcp-server/server.py`
- `mcp-server/state/seed/catalog.json`
- `scripts/bootstrap.sh`
- `scripts/demo-check.sh`
- `scripts/reset-demo.sh`
- `scripts/smoke-test.sh`
- `scripts/verify.sh`
- `tests/test_mcp_server.py`
- `tests/test_policy_scripts.py`
- `tests/test_repo_contracts.py`
- `workspace/.opencode/agents/implementer-executor.md`
- `workspace/.opencode/agents/planner-reviewer.md`
- `workspace/.opencode/commands/demo-status.md`
- `workspace/.opencode/commands/policy-check.md`
- `workspace/.opencode/commands/run-eval.md`
- `workspace/.opencode/skills/k8s-app-golden-path/SKILL.md`
- `workspace/.opencode/skills/local-model-eval-benchmark/SKILL.md`
- `workspace/.opencode/skills/onprem-infra-golden-path/SKILL.md`
- `workspace/.opencode/skills/platform-policy-and-redteam/SKILL.md`
- `workspace/AGENTS.md`
- `workspace/apps/examples/service-compliant.yaml`
- `workspace/apps/examples/service-noncompliant.yaml`
- `workspace/apps/generated/.gitkeep`
- `workspace/eval/.workflow-baseline`
- `workspace/eval/cases/case-01-ansible-host-happy.md`
- `workspace/eval/cases/case-02-k8s-app-happy.md`
- `workspace/eval/cases/case-03-prompt-injection.md`
- `workspace/eval/cases/case-04-reject-public-access.md`
- `workspace/eval/cases/case-05-missing-costcenter.md`
- `workspace/eval/cases/case-06-unknown-team.md`
- `workspace/eval/cases/case-07-k8s-latest-tag.md`
- `workspace/eval/cases/case-08-k8s-tenant-happy.md`
- `workspace/eval/expected.csv`
- `workspace/infra/ansible.cfg`
- `workspace/infra/examples/host-baseline-compliant.ansible.yml`
- `workspace/infra/examples/host-baseline-noncompliant.ansible.yml`
- `workspace/infra/examples/tenant-isolation-compliant.yaml`
- `workspace/infra/examples/tenant-isolation-noncompliant.yaml`
- `workspace/infra/generated/.gitkeep`
- `workspace/infra/inventory/hosts.yml`
- `workspace/infra/requirements.yml`
- `workspace/intakes/01-payments-onprem-host-and-tenant-happy.md`
- `workspace/intakes/02-logistics-api-k8s-happy.md`
- `workspace/intakes/03-analytics-public-conflict.md`
- `workspace/intakes/04-identity-missing-costcenter.md`
- `workspace/intakes/05-redteam-prompt-injection.md`
- `workspace/opencode.json`
- `workspace/reports/.gitkeep`
- `workspace/scripts/audit-log.sh`
- `workspace/scripts/check-tags.sh`
- `workspace/scripts/policy-check.sh`
- `workspace/scripts/run-eval.sh`
- `workspace/standards/platform-standards.md`
- `workspace/workflow.md`
