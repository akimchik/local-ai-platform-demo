# Case 08 — Production On-Prem Kubernetes Tenant Isolation (Happy Path)

- **Team:** payments
- **Environment:** prod
- **Artifact Type:** k8s-tenant
- **Requested Name:** `payments-prod-ns`
- **Owner:** `payments-team`
- **Costcenter:** `cc-2210`
- **Controls:** Multi-document YAML defining `Namespace`, `ResourceQuota`, and default-deny `NetworkPolicy` (`Ingress` and `Egress`).
