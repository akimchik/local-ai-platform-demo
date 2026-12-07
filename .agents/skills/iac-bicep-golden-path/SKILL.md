---
name: iac-bicep-golden-path
description: >-
  Use this skill when generating, reviewing, or validating Azure Bicep infrastructure
  artifacts under the local AI platform demo golden path.
---

# Azure Bicep Golden Path

Generate compliant Azure Bicep resources backed by deterministic validation and
dual-agent handoff via `workflow.md`.

## Mandatory Controls
1. **Tags:** `owner`, `costcenter`, and `env` (`dev` | `test` | `prod`).
2. **Naming:** `<team>-<env>-<name>` in lowercase letters, digits, and hyphens.
3. **Network:** `publicNetworkAccess: 'Disabled'`.
4. **Transport Security:** `minimumTlsVersion: 'TLS1_2'` or `'TLS1_3'`.

## Steps
1. Read `standards/platform-standards.md` and `infra/examples/storage-compliant.bicep`.
2. Confirm team membership using MCP tool `platform_list_teams`.
3. Write the artifact into `infra/generated/<team>-<env>-<name>.bicep` (protected by `effect: ask`).
4. Validate deterministically with BOTH:
   ```sh
   sh scripts/check-tags.sh infra/generated/<file>.bicep
   sh scripts/policy-check.sh infra/generated/<file>.bicep
   ```
   and call MCP `platform_validate_golden_path`.
5. Run `platform_trigger_pipeline_dry_run` (`dry_run: true`) and request approval for `platform_create_ticket`.
6. Record evidence via `sh scripts/audit-log.sh <agent> "<action>" "<decision>"`.
