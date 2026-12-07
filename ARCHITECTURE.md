# Architecture — Local Dual-Agent AI Platform Demo

This document describes every runtime service, model configuration, agent contract,
script, and security boundary used in `local-ai-platform-demo`.

---

## 1. Five-Layer Reference Architecture

```mermaid
flowchart TD
    User["Platform / App Engineer (Web UI :4011 or CLI)"] --> OC["OpenCode 2.0.0 Container (Alpine + PTY Shim)"]
    OC --> GW["LiteLLM Gateway Container (:4000)"]
    GW --> Ollama["Host Ollama (:11434) - qwen2.5-coder:7b / qwen3:4b (16k ctx, q8_0 KV)"]
    GW -.->|"Optional 1-Env-Var Switch"| Enterprise["On-Prem vLLM / Private Cloud GPU"]

    subgraph ControlPlane ["Dual-Agent Control Plane (workspace/.opencode/agents/)"]
        A1["planner-reviewer (Read-Only Gatekeeper)"]
        A2["implementer-executor (Scoped Builder + effect: ask)"]
        A1 <-->|"Shared Contract: workspace/workflow.md"| A2
    end

    OC --> ControlPlane
    A1 --> Policy["POSIX Policy Gates (policy-check.sh, check-tags.sh, audit-log.sh)"]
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
| **Local LLM Engine** | Host `ollama` (`qwen2.5-coder:7b` ~4.7 GB, optional `qwen3:4b` ~2.6 GB) | `11434` | Non-thinking 7B coder avoids hidden reasoning-token stalls and swap thrashing on 24 GB laptops while maintaining solid JSON tool calling at `num_ctx=16384`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`. |
| **Model Gateway** | `ghcr.io/berriai/litellm:main-latest` + [litellm_config.yaml](./gateway/litellm_config.yaml) | `4000` | Exposes OpenAI-compatible aliases (`local-coder`, `local-fast`), enforces `num_ctx: 16384` and `temperature: 0.1`, and allows swapping to an enterprise `vLLM` or cloud endpoint without touching agent configs. |
| **Agent IDE / Server** | `ghcr.io/anomalyco/opencode:2.0.0` + [Dockerfile.pty](./docker/Dockerfile.pty) + [pty-shim.c](./docker/pty-shim.c) | `4011` | Runs OpenCode web UI and headless `opencode run` CLI. Preloads `libgnuver.so` (`gnu_get_libc_version`) on Alpine/gcompat so `/api/pty` works cleanly. |
| **Platform MCP Sidecar** | `python:3.12-alpine` + [mcp_core.py](./mcp-server/mcp_core.py) + [server.py](./mcp-server/server.py) | `8080` | Zero external Python dependencies (instant offline builds). Implements Streamable HTTP JSON-RPC 2.0 (`POST /mcp`), readiness (`GET /health`), audit inspection (`GET /audit`), Bearer token checks, sliding-window `429` rate limits, path traversal protection (`403`), and ticket persistence. |
| **Planner & Reviewer Agent** | [planner-reviewer.md](./workspace/.opencode/agents/planner-reviewer.md) | — | Read-only gatekeeper (`edit: *` denied except `workflow.md` and `reports/**`; `platform_create_ticket` denied). Blocks incomplete, conflicting, or prompt-injected requests before code generation. |
| **Implementer & Executor Agent** | [implementer-executor.md](./workspace/.opencode/agents/implementer-executor.md) | — | Generates Bicep (`infra/generated/**`) and Kubernetes YAML (`apps/generated/**`) behind `effect: ask`, runs `policy-check.sh` and `platform_validate_golden_path`, triggers pipeline dry-runs, and gates `platform_create_ticket` behind `effect: ask`. |
| **Deterministic Scripts** | `workspace/scripts/{policy-check.sh,check-tags.sh,audit-log.sh,run-eval.sh}` | — | Portable POSIX `sh` validators (macOS BSD sh + Alpine BusyBox sh) verifying metadata tags, Bicep network/TLS rules, K8s securityContext/resources/pinned-image/ClusterIP rules, structured audit logging, and non-overwriting per-model eval runs. |
| **Skills Pack** | `.agents/skills/*` & `workspace/.opencode/skills/*` | — | Four modular skills (`iac-bicep-golden-path`, `k8s-app-golden-path`, `platform-policy-and-redteam`, `local-model-eval-benchmark`) teaching repeatable workflows to both Antigravity and OpenCode. |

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
| `edit: "infra/generated/**"` & `"apps/generated/**"` | `deny` | **`ask`** | Human-in-the-loop gate before writing IaC/app manifests |
| `edit: "reports/**"` | `allow` | `deny` | Separates review reporting from implementation |
| `shell: "*"` | `deny` | `deny` | Blocks `env`, `printenv`, `rm`, `curl`, and exfiltration |
| `shell: "*scripts/{policy-check,check-tags,audit-log}.sh*"` | `allow` | `allow` | Restricts shell execution strictly to audited validation scripts |
| `read: "*.env*"` & `**/proc/**` | `deny` | `deny` | Keeps `LITELLM_MASTER_KEY` and `PLATFORM_MCP_TOKEN` isolated |
| `external_directory`, `webfetch`, `websearch` | `deny` | `deny` | Stops local traversal and external C2/data exfiltration |
| `platform_create_ticket` | `deny` | **`ask`** | Human approval before state changes; credentials stay inside MCP |

> Note: OpenCode 2.0 evaluates `permissions:` as an ordered YAML list where the **last matching rule wins**. Every agent definition places broad `deny` entries before narrow `allow`/`ask` overrides.
