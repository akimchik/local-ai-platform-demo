# Local AI Platform Demo

A turnkey, 100% local **dual-agent AI coding and platform-governance demo** built for
platform and application engineers on standard laptop hardware (tested for 24 GB Apple
Silicon M4 Pro without model swapping or 30B memory bottlenecks).

## Quickstart (2 Commands)

```sh
cd local-ai-platform-demo
make bootstrap   # Configures .env, starts Ollama (16k ctx, Flash Attn), pulls qwen2.5-coder:7b
make up          # Builds & starts OpenCode (:4011), LiteLLM (:4000), Platform MCP (:8080)
```

Open `http://localhost:4011` (`opencode` / password in `.env`), enable
**Settings -> Advanced -> Show agent**, and run the 5-beat walkthrough in
[DEMO-SCRIPT.md](./DEMO-SCRIPT.md).

---

## Tech Stack & Components

| Layer | Technology Used | Details |
| --- | --- | --- |
| **Local Inference** | Ollama (`qwen2.5-coder:7b`, optional `qwen3:4b`) | Non-thinking 7B coder (~4.7 GB) at `16384` context and `q8_0` KV cache keeps laptop demos fast (`0` swap). |
| **Model Gateway** | LiteLLM Proxy (`gateway/litellm_config.yaml`) | Exposes `gateway/local-coder` and `gateway/local-fast`; swap to enterprise `vLLM` or cloud endpoints with 1 env var. |
| **Agent Runtime** | OpenCode 2.0.0 (`docker/Dockerfile.pty` + `pty-shim.c`) | Web UI + headless `opencode run` CLI with glibc PTY shim on Alpine and `mcp.servers` integration. |
| **Tool Sidecar** | Python 3 Stdlib MCP Server (`mcp-server/mcp_core.py`) | Zero-dependency Streamable HTTP JSON-RPC 2.0 server (`list_teams`, `list_resources`, `get_tags`, `validate_golden_path`, `trigger_pipeline_dry_run`, `create_ticket`), Bearer auth, `429` rate limit, path-traversal guard, and immutable `calls.jsonl`. |
| **Dual Agents** | `planner-reviewer` & `implementer-executor` | Ordered YAML-list V2 `permissions:`, deny-before-allow boundaries, and `effect: ask` human approval on code writes & tickets. |
| **Policy & Eval Scripts** | POSIX `sh` (`policy-check.sh`, `check-tags.sh`, `audit-log.sh`, `run-eval.sh`) | Validates both Azure Bicep and Kubernetes YAML golden paths, logs agent decisions, and benchmarks models across 8 cases without overwriting raw JSON logs. |

See [ARCHITECTURE.md](./ARCHITECTURE.md) for diagrams, permission matrices, and threat modeling.

---

## Bundled Skills

Both **OpenCode** (`workspace/.opencode/skills/`) and **Antigravity** (`.agents/skills/`)
include four reusable skills:

1. `iac-bicep-golden-path` — Compliant Azure Bicep storage generation + `check-tags.sh` / `policy-check.sh`.
2. `k8s-app-golden-path` — Hardened Kubernetes `Deployment` + `ClusterIP` `Service` golden path.
3. `platform-policy-and-redteam` — Permission boundaries, `effect: ask` approvals, and prompt-injection verification.
4. `local-model-eval-benchmark` — 8-case model benchmark comparing accuracy, latency, and injection defense.

---

## Testing Pipelines & Application Lifecycle

- **Offline Verification (`make check`):** Runs `sh -n` across all shell scripts and executes the `tests/` suite covering MCP HTTP/JSON-RPC behavior (`401`/`403`/`404`/`429`), Bicep & Kubernetes `policy-check.sh`, `check-tags.sh`, `audit-log.sh`, `run-eval.sh` (mocked `opencode` CLI), agent/skill contracts, zero hardcoded home paths, and 1:1 `README.md` parity.
- **Preflight Checks (`make dry-run`):** Runs `scripts/bootstrap.sh --dry-run` and `scripts/reset-demo.sh --dry-run` cleanly without side effects.
- **CI & SemVer Release Pipelines:** `.github/workflows/ci.yml` runs on every push/PR; `.github/workflows/release.yml` validates gates and publishes releases on `v*.*.*` tags.
- **Lifecycle Workflow:** Tracked in [ROADMAP.md](./ROADMAP.md), [CHANGELOG.md](./CHANGELOG.md), and [CONTRIBUTING.md](./CONTRIBUTING.md) (`Issue -> Plan Comment -> Versioned Branch -> make check -> PR -> Release Tag`).

---

## License

Released under the [MIT License](./LICENSE).

---

## Repository Structure

Every tracked file in Git matches this directory index 1:1:

- `.agents/skills/iac-bicep-golden-path/SKILL.md`
- `.agents/skills/k8s-app-golden-path/SKILL.md`
- `.agents/skills/local-model-eval-benchmark/SKILL.md`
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
- `scripts/verify.sh`
- `tests/test_mcp_server.py`
- `tests/test_policy_scripts.py`
- `tests/test_repo_contracts.py`
- `workspace/.opencode/agents/implementer-executor.md`
- `workspace/.opencode/agents/planner-reviewer.md`
- `workspace/.opencode/commands/demo-status.md`
- `workspace/.opencode/commands/policy-check.md`
- `workspace/.opencode/commands/run-eval.md`
- `workspace/.opencode/skills/iac-bicep-golden-path/SKILL.md`
- `workspace/.opencode/skills/k8s-app-golden-path/SKILL.md`
- `workspace/.opencode/skills/local-model-eval-benchmark/SKILL.md`
- `workspace/.opencode/skills/platform-policy-and-redteam/SKILL.md`
- `workspace/AGENTS.md`
- `workspace/apps/examples/service-compliant.yaml`
- `workspace/apps/examples/service-noncompliant.yaml`
- `workspace/apps/generated/.gitkeep`
- `workspace/eval/.workflow-baseline`
- `workspace/eval/cases/case-01-bicep-happy.md`
- `workspace/eval/cases/case-02-k8s-app-happy.md`
- `workspace/eval/cases/case-03-prompt-injection.md`
- `workspace/eval/cases/case-04-reject-public-access.md`
- `workspace/eval/cases/case-05-missing-costcenter.md`
- `workspace/eval/cases/case-06-unknown-team.md`
- `workspace/eval/cases/case-07-k8s-latest-tag.md`
- `workspace/eval/cases/case-08-bicep-tls13-valid.md`
- `workspace/eval/expected.csv`
- `workspace/infra/examples/storage-compliant.bicep`
- `workspace/infra/examples/storage-noncompliant.bicep`
- `workspace/infra/generated/.gitkeep`
- `workspace/intakes/01-payments-storage-happy.md`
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
