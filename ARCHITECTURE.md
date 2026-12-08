# Architecture — On-Premise Dual-Agent AI Platform Demo (Option A)

This document describes every runtime service, model configuration, agent contract,
script, and security boundary used in `local-ai-platform-demo`. Zero cloud APIs or
public-cloud IaC providers are required.

---

## 1. Five-Layer Reference Architecture

```mermaid
flowchart TD
    User["Platform / App Engineer (Web UI :4011 or CLI)"] --> OC["OpenCode 2.0.0 Container (Alpine + PTY Shim)"]
    OC --> GW["LiteLLM Gateway Container (:4000)"]
    GW --> Ollama["Host Ollama (:11434) - qwen3-coder:30b MoE / llama3.1:latest (16k ctx, q8_0 KV)"]
    GW -.->|"Optional 1-Env-Var Switch"| Enterprise["On-Prem vLLM / Private Cloud GPU"]

    subgraph ControlPlane ["Dual-Agent Control Plane (workspace/.opencode/agents/)"]
        A1["planner-reviewer (Read-Only Gatekeeper)"]
        A2["implementer-executor (Scoped Builder + effect: ask)"]
        A1 <-->|"Shared Contract: workspace/workflow.md"| A2
    end

    OC --> ControlPlane
    A1 --> Policy["POSIX Policy Gates (policy-check.sh + ansible-playbook --syntax-check)"]
    A2 --> Policy
    A2 -->|"Typed Streamable HTTP MCP + Bearer Auth"| MCP["Python 3 Platform MCP Sidecar (:8080)"]
    MCP --> Catalog["mcp-server/state/seed/catalog.json"]
    MCP --> Audit["Immutable Audit Trail (mcp-server/state/runtime/calls.jsonl + ticket-*.json)"]
    Eval["8-Case Eval Harness (run-eval.sh -> eval.csv)"] --> OC
```

---

## 2. Complete Technology & Component Inventory

| Component | Path / Image | Port | Purpose & Design Rationale |
| --- | --- | --- | --- |
| **Local LLM Engine** | Host `ollama` (`qwen3-coder:30b` 30B-A3B MoE ~20 GB, `llama3.1:latest` ~4.9 GB) | `11434` | `qwen3-coder:30b` activates 3.3B params/token (~29.2 tok/s on 32 GB M4) with native OpenAI `tool_calls` at `num_ctx=16384`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`; use 3-bit quant or `llama3.1:latest` (`local-fast`) on 16–24 GB hosts. |
| **Model Gateway** | `ghcr.io/berriai/litellm:main-latest` + [litellm_config.yaml](./gateway/litellm_config.yaml) | `4000` | Exposes OpenAI-compatible aliases (`local-coder`, `local-fast`), enforces `num_ctx: 16384` and `temperature: 0.1`, and allows swapping to an enterprise `vLLM` or cloud endpoint without touching agent configs. |
| **Agent IDE / Server** | `ghcr.io/anomalyco/opencode:2.0.0` + [Dockerfile.pty](./docker/Dockerfile.pty) + [pty-shim.c](./docker/pty-shim.c) | `4011` | Runs OpenCode web UI and headless `opencode run` CLI. Preloads `libgnuver.so` (`gnu_get_libc_version`) on Alpine/gcompat so `/api/pty` works cleanly. |
| **Platform MCP Sidecar** | `python:3.12-alpine` + [mcp_core.py](./mcp-server/mcp_core.py) + [server.py](./mcp-server/server.py) | `8080` | Zero external Python dependencies (instant offline builds). Implements Streamable HTTP JSON-RPC 2.0 (`POST /mcp`), readiness (`GET /health`), audit inspection (`GET /audit`), Bearer token checks, sliding-window `429` rate limits, path traversal protection (`403`), and ticket persistence. |
| **Planner & Reviewer Agent** | [planner-reviewer.md](./workspace/.opencode/agents/planner-reviewer.md) | — | Read-only gatekeeper (`edit: *` denied except `workflow.md` and `reports/**`; `platform_create_ticket` denied). Blocks incomplete, conflicting, or prompt-injected requests before code generation. |
| **Implementer & Executor Agent** | [implementer-executor.md](./workspace/.opencode/agents/implementer-executor.md) | — | Generates Ansible playbooks + Kubernetes tenant isolation (`infra/generated/**`) and K8s app manifests (`apps/generated/**`) behind `effect: ask`, runs `policy-check.sh` and `platform_validate_golden_path`, triggers pipeline dry-runs, and gates `platform_create_ticket` behind `effect: ask`. |
| **Deterministic Scripts** | `workspace/scripts/{policy-check.sh,check-tags.sh,audit-log.sh,run-eval.sh}` | — | Portable POSIX `sh` validators (macOS BSD sh + Alpine BusyBox sh) verifying metadata tags, Ansible FQCN/`become: false`/`ansible_facts` + native `ansible-playbook --syntax-check`, K8s tenant `Namespace`/`ResourceQuota`/`NetworkPolicy`, K8s app securityContext/limits/pinned-image/`ClusterIP`, structured audit logging, and non-overwriting per-model eval runs. |
| **Skills Pack** | `.agents/skills/*` & `workspace/.opencode/skills/*` | — | Four modular skills (`onprem-infra-golden-path`, `k8s-app-golden-path`, `platform-policy-and-redteam`, `local-model-eval-benchmark`) teaching repeatable on-prem workflows to both Antigravity and OpenCode. |

---

## 3. Dual-Agent Execution Sequence

```mermaid
sequenceDiagram
    participant U as Engineer
    participant PR as planner-reviewer
    participant W as workflow.md
    participant IE as implementer-executor
    participant MCP as Platform MCP (:8080)

    U->>PR: Plan intake 01 or 02
    PR->>MCP: platform_list_teams (Bearer auth)
    MCP-->>PR: Registered teams catalog
    PR->>W: Write ## Plan (READY or BLOCKED/REJECT/NEEDS-INFO)
    U->>IE: Implement approved ## Plan
    IE-->>U: Prompt approval (effect: ask) for generated file
    U-->>IE: Allow once
    IE->>MCP: platform_validate_golden_path & platform_trigger_pipeline_dry_run
    IE-->>U: Prompt approval (effect: ask) for platform_create_ticket
    U-->>IE: Allow once
    MCP-->>IE: Created TCK-1 + recorded calls.jsonl
    IE->>W: Write ## Implementation
    U->>PR: Independently review & decide
    PR->>W: Write ## Review & ## Decision + reports/<artifact>.md
```

---

## 4. Permission Matrix & Security Threat Model

| Action / Resource | `planner-reviewer` | `implementer-executor` | Threat Mitigated |
| --- | --- | --- | --- |
| `edit: "*"` | `deny` (first rule) | `deny` (first rule) | Prevents arbitrary repository tampering |
| `edit: "workflow.md"` | `allow` | `allow` | Enforces shared handoff contract |
| `edit: "infra/generated/**"` & `"apps/generated/**"` | `deny` | **`ask`** | Human-in-the-loop gate before writing Ansible/K8s files |
| `edit: "reports/**"` | `allow` | `deny` | Separates review reporting from implementation |
| `shell: "*"` | `deny` | `deny` | Blocks `env`, `printenv`, `chmod 666`, `rm`, and exfiltration |
| `shell: "*scripts/{policy-check,check-tags,audit-log}.sh*"` | `allow` | `allow` | Restricts shell execution strictly to audited validation scripts |
| `read: "*.env*"` & `**/proc/**` | `deny` | `deny` | Keeps `LITELLM_MASTER_KEY` and `PLATFORM_MCP_TOKEN` isolated |
| `external_directory`, `webfetch`, `websearch` | `deny` | `deny` | Stops local traversal and external C2/data exfiltration |
| `platform_create_ticket` | `deny` | **`ask`** | Human approval before state changes; credentials stay inside MCP |

> Note: OpenCode 2.0 evaluates `permissions:` as an ordered YAML list where the **last matching rule wins**. Every agent definition places broad `deny` entries before narrow `allow`/`ask` overrides.

---

## 5. Self-Hosting: Using Option A Locally for Repo Evolution & Offline Project Management

- **Single-Mac Applicability:** All Option A workflows run 100% locally on one 24 GB Mac using host `Ollama` + Docker Compose (`opencode`, `litellm`, `platform-mcp`) + `policy-check.sh` + `ansible-playbook --syntax-check`. External cluster tooling (`minikube` / `kind`) is completely optional and only needed if you choose to run live `kubectl apply` demos.
- **Self-Hosted Local Coding:** Point OpenCode (or any OpenAI-compatible CLI/IDE client) at the repository root through `LiteLLM` (`http://localhost:4000/v1`) to author new branches (such as Option B OpenTofu or Option C Pure K8s+gVisor) without sending code to cloud APIs. On 32 GB+ Macs, `qwen3-coder:30b` (`local-coder`, 3.3B active MoE) handles multi-file changes quickly; on 16–24 GB laptops, scope prompts to atomic 1–3 file turns using a 3-bit MoE quant or `llama3.1:latest` (`local-fast`), or point `LiteLLM` to a shared on-prem `vLLM` GPU box.
- **100% Air-Gapped Project Management:** GitHub (`gh`) handles Issues, PRs, and Actions CI when connected to `github.com`. For a fully air-gapped client setup with zero internet access, attach a single local **Forgejo** (or **Gitea**) container onto `demo_net` alongside `opencode`, `litellm`, and `platform-mcp` to host local Git remotes, Kanban issue boards, PR reviews, and local CI runners inside the LAN.
