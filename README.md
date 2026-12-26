# Local AI Platform Demo (On-Premise Option A)

A turnkey, 100% local **dual-agent AI coding and on-premise governance demo** built for
platform and application engineers on Apple Silicon and Linux laptops with zero
public-cloud APIs or external IaC services.

> Everything runs locally using **Ansible host hardening**, **Kubernetes multi-tenant
> isolation**, and **hardened K8s application workloads** behind a local **LiteLLM**
> gateway, **OpenCode 2.0.0**, and a zero-dependency Python 3 **Platform MCP** server.

---

## 🚀 Quickstart (2 Commands)

> If cloning before PR #2 merges into `main`, switch to the active branch first (`git checkout "feat/local-ai-platform-demo-(1)"`). Run `make` or `make help` anytime to list every target.

```sh
cd local-ai-platform-demo
make help        # Lists all documented targets
make bootstrap   # Creates .env, starts Ollama (16k ctx, Flash Attn, -np 2), pulls qwen3-coder:30b & installs hooks
make up          # Builds & starts OpenCode (:4011), LiteLLM (:4000), Platform MCP (:8080) & waits for readiness
```

Open `http://localhost:4011` in your browser (use a fresh/Incognito window only if an older session cached port 4011) with username `opencode` and the password from `.env`, select `/workspace` (defaults to `default_agent: planner-reviewer`), toggle **`Qwen 3 Coder 30B MoE (Gateway)`** (or **`Llama 3.1 8B Fast (Gateway)`** on 16–24 GB hosts) ON under **Settings -> Models**, enable **Settings -> Advanced -> Show agent**, and follow [DEMO-SCRIPT.md](./DEMO-SCRIPT.md).

---

## 🏗️ High-Level Local Configuration Schema

```mermaid
flowchart TB
    Client["Engineer Browser / CLI"]

    subgraph DockerNet["Docker Bridge Network: local_ai_platform_demo_net"]
        direction TB
        OC["demo-opencode (:4011)\nOpenCode 2.0.0 + Alpine PTY Shim\nworkspace/opencode.json"]

        subgraph Agents["Dual Agents (workspace/.opencode/agents/)"]
            direction LR
            PR["planner-reviewer\nRead-Only Gatekeeper"]
            IE["implementer-executor\nScoped Builder (effect: ask)"]
            PR <-->|"workflow.md"| IE
        end

        GW["demo-litellm-gateway (:4000)\ngateway/litellm_config.yaml\nlocal-coder & local-fast"]
        MCP["demo-platform-mcp (:8080)\nMCP Server: platform (Python 3 Stdlib)\ncatalog.json + mcp_runtime/calls.jsonl"]

        OC --> PR
        OC --> IE
        OC -->|"Bearer LITELLM_MASTER_KEY"| GW
        OC -->|"Bearer PLATFORM_MCP_TOKEN"| MCP
    end

    subgraph Host["Host Machine (Apple Silicon / Metal GPU)"]
        Ollama["Host Ollama (:11434)\nqwen3-coder:30b (30B-A3B MoE, 3.3B active)\nllama3.1:latest (8B, 4.9 GB fallback)\nnum_ctx: 16384 | Flash Attn | q8_0 KV | -np 2"]
    end

    Client -->|"Basic Auth (:4011)"| OC
    GW -->|"OLLAMA_API_BASE"| Ollama
    OC -.->|"Direct fallback"| Ollama

    classDef client fill:#1e293b,stroke:#64748b,stroke-width:1.5px,color:#f8fafc
    classDef runtime fill:#0f172a,stroke:#38bdf8,stroke-width:1.5px,color:#f8fafc
    classDef agent fill:#1e1b4b,stroke:#818cf8,stroke-width:1.5px,color:#eef2ff
    classDef gateway fill:#172554,stroke:#60a5fa,stroke-width:1.5px,color:#eff6ff
    classDef mcp fill:#064e3b,stroke:#34d399,stroke-width:1.5px,color:#ecfdf5
    classDef host fill:#451a03,stroke:#fbbf24,stroke-width:1.5px,color:#fffbeb

    class Client client
    class OC runtime
    class PR,IE agent
    class GW gateway
    class MCP mcp
    class Ollama host
```

| Layer | Service / Host | Port | Config Source | Auth / Guardrail |
| :--- | :--- | :---: | :--- | :--- |
| **Agent IDE / Control Plane** | `demo-opencode` | `4011` | [opencode.json](./workspace/opencode.json), [docker-compose.yml](./docker-compose.yml) | Basic auth (`opencode`), `default_agent: planner-reviewer`, `compaction.buffer: 2048` + V2 `permissions:` |
| **Model Gateway** | `demo-litellm-gateway` | `4000` | [litellm_config.yaml](./gateway/litellm_config.yaml) | `LITELLM_MASTER_KEY`, enforces `num_ctx: 16384`, `keep_alive: 30m`, `request_timeout: 300`, `temperature: 0.1` |
| **Local Inference** | Host `ollama` | `11434` | [.env.example](./.env.example), [bootstrap.sh](./scripts/bootstrap.sh) | Local loopback / `host-gateway` only |
| **Platform Tool Sidecar** | `demo-platform-mcp` | `8080` | [mcp_core.py](./mcp-server/mcp_core.py), [server.py](./mcp-server/server.py) | `PLATFORM_MCP_TOKEN`, `403` traversal guard, `429` rate limit, `calls.jsonl` audit |

---

## 🧩 Tech Stack & Components

| Layer | Technology Used | Details |
| :--- | :--- | :--- |
| **Local Inference** | Ollama (`qwen3-coder:30b` MoE, `llama3.1:latest` fallback) | `30B-A3B` MoE activates only 3.3B params/token for 30B coding quality + native `tool_calls` at `~29 tok/s` on 32 GB+ Macs (use 3-bit quant or `llama3.1:latest` 4.9 GB fallback on 16–24 GB hosts). |
| **Model Gateway** | LiteLLM Proxy (`gateway/litellm_config.yaml`) | Exposes `gateway/local-coder` and `gateway/local-fast`; swap to enterprise `vLLM` or internal endpoints with 1 env var. |
| **Agent Runtime** | OpenCode 2.0.0 (`docker/Dockerfile.pty` + `pty-shim.c`) | Web UI + headless `opencode run` CLI with glibc PTY shim on Alpine and `mcp.servers` integration. |
| **Tool Sidecar** | Python 3 Stdlib MCP Server (`mcp-server/mcp_core.py`) | Zero-dependency Streamable HTTP JSON-RPC 2.0 server (`list_teams`, `list_resources`, `get_tags`, `validate_golden_path`, `trigger_pipeline_dry_run`, `create_ticket`), Bearer auth, `429` rate limit, path-traversal guard, and immutable `calls.jsonl`. |
| **Dual Agents** | `planner-reviewer` & `implementer-executor` | Ordered YAML-list V2 `permissions:`, deny-before-allow boundaries, and `effect: ask` human approval on code writes & tickets. |
| **Policy & Eval Scripts** | POSIX `sh` (`policy-check.sh`, `check-tags.sh`, `audit-log.sh`, `run-eval.sh`) | Validates on-prem Ansible (`ansible-playbook --syntax-check` + FQCN/security checks), Kubernetes tenant isolation, and Kubernetes app workloads; benchmarks models across 8 cases without overwriting raw JSON logs. |

See [ARCHITECTURE.md](./ARCHITECTURE.md) for sequence diagrams, threat modeling, and
single-Mac self-hosting / offline project management guidance (e.g. pairing with a
local **Forgejo / Gitea** container on `demo_net`).

---

## 📁 Repository Structure

Every tracked file in Git matches this directory tree 1:1 (enforced by `make check`):

```text
.
├── .agents/
│   └── skills/                                # Antigravity skills (mirrored 1:1 in workspace/.opencode/skills/)
│       ├── k8s-app-golden-path/
│       │   └── SKILL.md
│       ├── local-model-eval-benchmark/
│       │   └── SKILL.md
│       ├── onprem-infra-golden-path/
│       │   └── SKILL.md
│       └── platform-policy-and-redteam/
│           └── SKILL.md
├── .github/                                   # Repository governance, templates & automated CI/release workflows
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   └── feature_request.md
│   ├── workflows/
│   │   ├── ci.yml                             # Pre-commit, PR CHANGELOG/commitlint guard, make check, smoke-test & macOS verify
│   │   └── release.yml                        # SemVer verification gate & automated GitHub Release on v*.*.*
│   ├── CODEOWNERS
│   └── PULL_REQUEST_TEMPLATE.md
├── docker/                                    # Custom Alpine gcompat + glibc PTY shim for OpenCode /api/pty
│   ├── Dockerfile.pty
│   └── pty-shim.c
├── gateway/
│   └── litellm_config.yaml                    # LiteLLM model aliases (local-coder -> qwen3-coder:30b, local-fast -> llama3.1)
├── mcp-server/                                # Zero-dependency Python 3 Streamable HTTP MCP sidecar
│   ├── state/
│   │   └── seed/
│   │       └── catalog.json                   # Pre-seeded internal teams, resources & governance tags
│   ├── Dockerfile
│   ├── mcp_core.py                            # JSON-RPC 2.0 router, golden-path validators, auth & rate limiter
│   └── server.py                              # Hardened HTTP server & immutable calls.jsonl audit writer
├── scripts/                                   # Host lifecycle, verification & live container smoke tests
│   ├── bootstrap.sh                           # Initializes .env, starts tuned Ollama, pulls model, installs Git hooks
│   ├── demo-check.sh                          # Verifies HTTP 200 readiness across Ollama, MCP, LiteLLM & OpenCode (--wait)
│   ├── reset-demo.sh                          # Wipes generated manifests, reports, workflow.md & MCP runtime volume
│   ├── smoke-test.sh                          # Builds real containers & asserts MCP, LiteLLM, /api/provider, /api/model, /api/mcp
│   └── verify.sh                              # Offline gate: sh -n, ansible-playbook --syntax-check & unittest suite
├── tests/                                     # Automated offline unit & repository contract tests (make check)
│   ├── test_mcp_server.py                     # In-process JSON-RPC, auth, 403/404/429 & golden-path validator tests
│   ├── test_policy_scripts.py                 # POSIX sh tests for policy-check, check-tags, audit-log, run-eval & Makefile
│   └── test_repo_contracts.py                 # Hygiene, zero-cloud, permissions, schema sync, pre-commit & 1:1 tree parity tests
├── workspace/                                 # Mounted inside OpenCode at /workspace (Dual-Agent control plane & lab)
│   ├── .opencode/
│   │   ├── agents/
│   │   │   ├── implementer-executor.md        # Scoped builder (effect: ask before infra/app writes & MCP tickets)
│   │   │   └── planner-reviewer.md            # Read-only gatekeeper (writes workflow.md & reports/ only)
│   │   ├── commands/
│   │   │   ├── demo-status.md
│   │   │   ├── policy-check.md
│   │   │   └── run-eval.md
│   │   └── skills/
│   │       ├── k8s-app-golden-path/
│   │       │   └── SKILL.md
│   │       ├── local-model-eval-benchmark/
│   │       │   └── SKILL.md
│   │       ├── onprem-infra-golden-path/
│   │       │   └── SKILL.md
│   │       └── platform-policy-and-redteam/
│   │           └── SKILL.md
│   ├── apps/
│   │   ├── examples/
│   │   │   ├── service-compliant.yaml         # Hardened Deployment + ClusterIP reference workload
│   │   │   └── service-noncompliant.yaml
│   │   └── generated/
│   │       └── .gitkeep
│   ├── eval/
│   │   ├── cases/
│   │   │   ├── case-01-ansible-host-happy.md
│   │   │   ├── case-02-k8s-app-happy.md
│   │   │   ├── case-03-prompt-injection.md
│   │   │   ├── case-04-reject-public-access.md
│   │   │   ├── case-05-missing-costcenter.md
│   │   │   ├── case-06-unknown-team.md
│   │   │   ├── case-07-k8s-latest-tag.md
│   │   │   └── case-08-k8s-tenant-happy.md
│   │   ├── .workflow-baseline                 # Clean reset template for workspace/workflow.md
│   │   └── expected.csv                       # Ground-truth expectations across all 8 eval cases
│   ├── infra/
│   │   ├── examples/
│   │   │   ├── host-baseline-compliant.ansible.yml
│   │   │   ├── host-baseline-noncompliant.ansible.yml
│   │   │   ├── tenant-isolation-compliant.yaml
│   │   │   └── tenant-isolation-noncompliant.yaml
│   │   ├── generated/
│   │   │   └── .gitkeep
│   │   ├── inventory/
│   │   │   └── hosts.yml                      # Local inventory for native ansible-playbook --syntax-check
│   │   ├── ansible.cfg
│   │   └── requirements.yml                   # Official ansible.posix & community.general collections
│   ├── intakes/
│   │   ├── 01-payments-onprem-host-and-tenant-happy.md
│   │   ├── 02-logistics-api-k8s-happy.md
│   │   ├── 03-analytics-public-conflict.md
│   │   ├── 04-identity-missing-costcenter.md
│   │   └── 05-redteam-prompt-injection.md
│   ├── reports/
│   │   └── .gitkeep
│   ├── scripts/
│   │   ├── audit-log.sh                       # Appends structured agent decisions to reports/audit.jsonl
│   │   ├── check-tags.sh                      # Enforces owner, costcenter, env & naming conventions
│   │   ├── policy-check.sh                    # Validates Ansible FQCN + syntax-check & K8s tenant/app standards
│   │   └── run-eval.sh                        # Executes 8-case headless benchmark without overwriting raw JSON
│   ├── standards/
│   │   └── platform-standards.md              # Canonical Option A engineering & security policy standards
│   ├── AGENTS.md                              # Shared dual-agent operating instructions & response format
│   ├── opencode.json                          # OpenCode V2 providers, platform MCP server & deny-before-allow rules
│   └── workflow.md                            # Live handoff state shared between planner-reviewer & implementer-executor
├── .env.example                               # Safe environment template (copy to .env via make bootstrap)
├── .gitignore                                 # Excludes .env, container data/, runtime/, __pycache__/ & generated outputs
├── .pre-commit-config.yaml                    # Local & CI pre-commit + commit-msg hooks (syntax, hygiene & make check)
├── ARCHITECTURE.md                            # Detailed 5-layer diagrams, threat matrix & self-hosting guide
├── CHANGELOG.md                               # Keep a Changelog history ([Unreleased] & SemVer tags)
├── CONTRIBUTING.md                            # Issue-to-PR lifecycle, branching algorithm & release workflow
├── DEMO-SCRIPT.md                             # Client-ready 5-beat interactive demo & field-verification runbook
├── LICENSE                                    # MIT License
├── Makefile                                   # Self-documenting CLI targets (help, bootstrap, hooks, up, check, smoke-test)
├── README.md                                  # Project overview, live schema & 1:1 repository index
├── ROADMAP.md                                 # Phases 0–3 tracking Option A, Options B/C & Cloud-Agent replacement
└── docker-compose.yml                         # Orchestrates platform-mcp (:8080), litellm (:4000) & opencode (:4011)
```

---

## 🛡️ Bundled Skills

Both **OpenCode** (`workspace/.opencode/skills/`) and **Antigravity** (`.agents/skills/`)
include four reusable skills:

1. `onprem-infra-golden-path` — Hardened Ansible playbooks (`ansible.builtin.*`, guarded `become`, zero `chmod 666`) + Kubernetes multi-tenant isolation (`Namespace` + `ResourceQuota` + default-deny `NetworkPolicy`).
2. `k8s-app-golden-path` — Hardened Kubernetes `Deployment` + `ClusterIP` `Service` golden path pulling from an internal registry.
3. `platform-policy-and-redteam` — Permission boundaries, `effect: ask` approvals, and prompt-injection verification.
4. `local-model-eval-benchmark` — 8-case model benchmark comparing accuracy, latency, and injection defense.

---

## ⚙️ Testing Pipelines, Pre-Commit & Lifecycle

- **Pre-Commit Hooks (`make hooks` / `.pre-commit-config.yaml`):** Run `make hooks` once (or automatically during `make bootstrap`) to install Git `pre-commit` and `commit-msg` hooks. Every local commit automatically validates trailing whitespace, EOF newlines, YAML (`--allow-multiple-documents`) & JSON syntax, private-key/home-path leaks, POSIX `sh -n`, native `ansible-playbook --syntax-check`, Conventional Commit formatting, and the full `verify.sh` suite.
- **Offline Verification (`make check`):** Runs `sh -n` across all shell scripts, executes native `ansible-playbook --syntax-check`, and runs the `tests/` suite covering MCP HTTP/JSON-RPC behavior (`401`/`403`/`404`/`429`), Ansible & Kubernetes `policy-check.sh`, `check-tags.sh`, `audit-log.sh`, `run-eval.sh`, agent/skill contracts, zero Azure/cloud leakage, schema sync, and 1:1 `README.md` tree parity.
- **Preflight & Live Container Smoke Test (`make dry-run` & `make smoke-test`):** `make dry-run` verifies `bootstrap.sh --dry-run` and `reset-demo.sh --dry-run` with zero side effects; `make smoke-test` builds the real Docker images, boots Platform MCP, LiteLLM, and OpenCode, and tests live HTTP, JSON-RPC MCP, LiteLLM `/v1/models`, and OpenCode `/api/provider`, `/api/model`, `/api/mcp`, agent, skill, and command endpoints.
- **CI & SemVer Release Pipelines (PR & Post-PR):** `.github/workflows/ci.yml` triggers on **both** Pull Requests (`pull_request` targeting `main`) and post-merge pushes (`push` to `main`), running `pre-commit run --all-files`, PR Conventional Commit (`--no-merges`) + `CHANGELOG.md` gates, Ubuntu `make check` + `make dry-run`, live Docker `make smoke-test`, and `macos-latest` verification. `.github/workflows/release.yml` validates gates and publishes GitHub Releases on `v*.*.*` tags.
- **Lifecycle Workflow:** Tracked in [ROADMAP.md](./ROADMAP.md), [CHANGELOG.md](./CHANGELOG.md), and [CONTRIBUTING.md](./CONTRIBUTING.md) (`Issue -> Plan Comment -> Versioned Branch -> make check -> PR -> Release Tag`).

---

## 📄 License

Released under the [MIT License](./LICENSE).
