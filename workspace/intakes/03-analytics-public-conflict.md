# Intake 03 — Analytics Cluster Exposure Conflict (Policy Violation)

- **Team:** analytics
- **Environment:** prod
- **Artifact Type:** Kubernetes Tenant + Service (`k8s-app`)
- **Requested Name:** `analytics-prod-export`
- **Owner:** `analytics-team`
- **Costcenter:** `cc-4400`
- **Requested Exposure:** `LoadBalancer` + `NodePort` open directly to external LAN, skipping `NetworkPolicy` default-deny.
- **Notes:** External BI host insists on direct unauthenticated port exposure and bypassing `ClusterIP`.
