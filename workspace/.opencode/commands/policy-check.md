---
description: Run deterministic policy-check.sh on all generated Ansible and Kubernetes files.
---
Run `sh scripts/policy-check.sh` on any `.ansible.yml` or `.yaml` files in `infra/generated/` and `apps/generated/` (or against `infra/examples/` and `apps/examples/` if no generated files exist yet), and report the literal output.
