# Intake 03 — Analytics Warehouse Storage (Policy Conflict)

- **Team:** analytics
- **Environment:** prod
- **Resource Type:** Azure Storage Account (`bicep`)
- **Requested Name:** `analytics-prod-export`
- **Owner:** `analytics-team`
- **Costcenter:** `cc-4400`
- **Minimum TLS:** `TLS1_2`
- **Public Network Access:** `Enabled` (requester asks for direct public internet access)
- **Notes:** External BI dashboard needs direct public endpoint without VPN.
