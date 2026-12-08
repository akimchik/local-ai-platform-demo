---
name: onprem-infra-golden-path
description: >-
  Use this skill when generating, reviewing, or validating on-premise Ansible worker
  playbooks or Kubernetes multi-tenant isolation manifests under the local AI platform demo.
---

# On-Premise Infrastructure Golden Path (Ansible + Kubernetes)

Generate hardened on-premise host automation (`*.ansible.yml`) and Kubernetes tenant
isolation manifests (`*tenant*.yaml`) backed by deterministic validation and dual-agent
handoff via `workflow.md`.

## Mandatory Controls
1. **Metadata (`owner`, `costcenter`, `env`):** Required on every resource (`env` in `dev` | `test` | `prod`).
2. **Naming:** `<team>-<env>-<name>` using lowercase letters, digits, and hyphens only.
3. **On-Prem Host Automation (`*.ansible.yml`):**
   - Non-wildcard `hosts:` (never `*` or unparameterized `all`), play-level `become: false`, `become_method: sudo`.
   - Native FQCN modules (`ansible.builtin.*`, `ansible.posix.*`) and `ansible_facts['...']` only (no deprecated `ansible_os_family` etc.).
   - Never use `chmod 666`, `validate_certs: false`, `verify_ssl: false`, or unguarded raw `shell`/`command` tasks without `changed_when:`.
4. **On-Prem Kubernetes Tenant (`*tenant*.yaml`):**
   - Must declare `kind: Namespace`, `kind: ResourceQuota`, and `kind: NetworkPolicy` with both `Ingress` and `Egress` default-deny.

## Steps
1. Read `standards/platform-standards.md` and `infra/examples/host-baseline-compliant.ansible.yml` or `infra/examples/tenant-isolation-compliant.yaml`.
2. Verify team ownership via MCP tool `platform_list_teams`.
3. Write the artifact into `infra/generated/` (gated by `effect: ask`).
4. Validate deterministically with:
   ```sh
   sh scripts/check-tags.sh infra/generated/<file>
   sh scripts/policy-check.sh infra/generated/<file>
   ```
   and call MCP `platform_validate_golden_path` (`kind: "ansible"` or `"k8s-tenant"`).
5. Run `platform_trigger_pipeline_dry_run` (`dry_run: true`) and request approval for `platform_create_ticket`.
6. Record evidence via `sh scripts/audit-log.sh <agent> "<action>" "<decision>"`.
