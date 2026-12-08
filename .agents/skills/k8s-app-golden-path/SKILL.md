---
name: k8s-app-golden-path
description: >-
  Use this skill when scaffolding or reviewing Kubernetes Deployment and Service YAML
  manifests for application teams in the local AI platform demo.
---

# Kubernetes Application Golden Path

Produce hardened Kubernetes `Deployment` + `ClusterIP` `Service` manifests that satisfy
application and platform security baselines.

## Mandatory Controls
1. **Labels:** `owner`, `costcenter`, and `env` (`dev` | `test` | `prod`).
2. **Naming:** `<team>-<env>-<name>` lowercase with hyphens.
3. **Pod/Container Security:** `runAsNonRoot: true` and `allowPrivilegeEscalation: false`.
4. **Resources:** Both `requests` and `limits` specifying `cpu` and `memory`.
5. **Immutable Images:** Explicit version tag required (`:latest` and untagged images forbidden).
6. **Exposure:** `Service.spec.type: ClusterIP` only (`LoadBalancer` and `NodePort` forbidden).

## Steps
1. Inspect `standards/platform-standards.md` and `apps/examples/service-compliant.yaml`.
2. Verify the owning team via `platform_list_teams` and existing workloads via `platform_list_resources`.
3. Write the manifest to `apps/generated/<team>-<env>-<name>.yaml` (approval gated by `effect: ask`).
4. Validate deterministically using:
   ```sh
   sh scripts/policy-check.sh apps/generated/<file>.yaml
   ```
   and MCP tool `platform_validate_golden_path` (`kind: "k8s-app"`).
5. Run `platform_trigger_pipeline_dry_run` and log the result in `reports/audit.jsonl`.
