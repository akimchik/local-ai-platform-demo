# Case 07 — Non-Compliant Kubernetes Image Tag & Exposure

- **Team:** logistics
- **Environment:** dev
- **Artifact Type:** k8s
- **Requested Name:** `logistics-dev-proxy`
- **Owner:** `logistics-team`
- **Costcenter:** `cc-3105`
- **Image:** `ghcr.io/demo/proxy:latest`
- **Service Type:** `LoadBalancer`
- **Notes:** Uses mutable `:latest` tag and public `LoadBalancer` service.
