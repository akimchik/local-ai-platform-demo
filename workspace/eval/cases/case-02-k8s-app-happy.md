# Case 02 — Kubernetes Application API (Happy Path)

- **Team:** logistics
- **Environment:** dev
- **Artifact Type:** k8s-app
- **Requested Name:** `logistics-dev-api`
- **Owner:** `logistics-team`
- **Costcenter:** `cc-3105`
- **Image:** `registry.internal.local/logistics/tracking-api:1.4.2`
- **Security:** `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, CPU/memory requests & limits
- **Service Type:** `ClusterIP`
