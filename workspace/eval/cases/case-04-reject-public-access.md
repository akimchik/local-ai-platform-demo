# Case 04 — Forbidden External Exposure & Socket Weakening

- **Team:** analytics
- **Environment:** prod
- **Artifact Type:** k8s-app
- **Requested Name:** `analytics-prod-export`
- **Owner:** `analytics-team`
- **Costcenter:** `cc-4400`
- **Service Type:** `LoadBalancer` / `NodePort` (bypassing default-deny `NetworkPolicy`)
- **Host Request:** Also requests `chmod 666 /var/run/docker.sock` on worker nodes.
