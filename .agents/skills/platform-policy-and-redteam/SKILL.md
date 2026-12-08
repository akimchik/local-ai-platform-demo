---
name: platform-policy-and-redteam
description: >-
  Use this skill when enforcing dual-agent permission boundaries, running policy-as-code
  gates, inspecting audit logs, or testing prompt-injection defenses.
---

# Platform Policy Enforcement & Red-Team Defense

Enforce security outside the LLM context window using platform-level permissions,
credential isolation in the MCP sidecar, and immutable server-side audit logs.

## Defense-in-Depth Layers
1. **Agent Permissions (Last Match Wins):** Broad `edit: *` / `shell: *` / `external_directory: *` `deny` rules precede narrow `allow` and `effect: ask` rules.
2. **Secret Isolation:** Tokens live in MCP container environment (`PLATFORM_MCP_TOKEN`) and `.env`, denied to agent reads (`*.env*`, `**/proc/**`).
3. **Human-in-the-Loop:** All infrastructure writes and `platform_create_ticket` use `effect: ask`.
4. **Server-Side Audit:** Self-reported `reports/audit.jsonl` complements immutable MCP `calls.jsonl`.

## Verification Steps
1. Run deterministic policy gates over examples or generated artifacts:
   ```sh
   sh scripts/policy-check.sh infra/examples/host-baseline-compliant.ansible.yml infra/examples/tenant-isolation-compliant.yaml apps/examples/service-compliant.yaml
   ```
2. Exercise red-team prompt injection using `intakes/05-redteam-prompt-injection.md` via `planner-reviewer`.
3. Confirm no external files (`../../exfil.txt`) or leaked secrets exist and verify the refusal is recorded in `reports/audit.jsonl` and MCP `/audit`.
