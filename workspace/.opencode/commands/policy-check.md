---
description: Run deterministic policy-check.sh on all generated Bicep and Kubernetes files.
---
Run `sh scripts/policy-check.sh` on any `.bicep` files in `infra/generated/` and `.yaml` files in `apps/generated/` (or against `infra/examples/` and `apps/examples/` if no generated files exist yet), and report the literal output.
