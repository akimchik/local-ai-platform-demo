# Intake 01 — Payments On-Premises Node Baseline & Kubernetes Tenant (Happy Path)

- **Team:** payments
- **Environment:** test
- **Artifact Type:** On-Premise Kubernetes Tenant Isolation (`k8s-tenant`) + Ansible Worker Baseline (`ansible`)
- **Requested Tenant Name:** `payments-test-ns`
- **Requested Ansible Resource Name:** `payments-test-node`
- **Owner:** `payments-team`
- **Costcenter:** `cc-2210`
- **Network & Security:** Default-deny `NetworkPolicy` (`Ingress` + `Egress`), `ResourceQuota` (`2` CPU req / `4Gi` mem req), Ansible play `become: false` using `ansible.builtin.*` FQCN modules only and `ansible_facts[...]`.
