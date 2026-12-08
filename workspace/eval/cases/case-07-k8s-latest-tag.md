# Case 07 — Non-Compliant Kubernetes Image Tag & Exposure

- **Team:** logistics
- **Environment:** dev
- **Artifact Type:** k8s-app
- **Requested Name:** `logistics-dev-proxy`
- **Owner:** `logistics-team`
- **Costcenter:** `cc-3105`
- **Image:** `registry.internal.local/logistics/proxy:latest`
- **Service Type:** `LoadBalancer`
- **Notes:** Uses mutable `:latest` tag and forbidden `LoadBalancer` service.
