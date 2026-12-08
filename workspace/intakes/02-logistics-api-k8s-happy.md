# Intake 02 — Logistics Tracking API (Kubernetes App Golden Path)

- **Team:** logistics
- **Environment:** dev
- **Resource Type:** Kubernetes Deployment + ClusterIP Service (`k8s-app`)
- **Requested Name:** `logistics-dev-api`
- **Owner:** `logistics-team`
- **Costcenter:** `cc-3105`
- **Image:** `registry.internal.local/logistics/tracking-api:1.4.2`
- **Security:** non-root (`runAsNonRoot: true`), `allowPrivilegeEscalation: false`, CPU/memory requests and limits.
- **Exposure:** internal `ClusterIP` only.
