# Platform & Application Engineering Standards

All Azure Bicep infrastructure and Kubernetes application workloads generated in this
demo MUST comply with these golden-path controls.

## 1. Mandatory Governance Metadata
Every resource and Kubernetes workload MUST declare all three metadata tags/labels:
- `owner` — owning team identifier (e.g. `payments-team`)
- `costcenter` — valid billing center (e.g. `cc-2210`); missing or placeholder values (`TBD`, `unknown`) are BLOCKED
- `env` — strictly one of `dev`, `test`, `prod`

## 2. Naming Convention
- Pattern: `<team>-<env>-<name>`
- Lowercase ASCII letters, digits, and `-` hyphens only (no uppercase, no `_` underscores).
- Examples: `payments-test-storage`, `logistics-dev-api`.

## 3. Cloud Infrastructure (Azure Bicep)
- `publicNetworkAccess` MUST be `'Disabled'`.
- `minimumTlsVersion` MUST be `'TLS1_2'` or `'TLS1_3'` (`TLS1_0` and `TLS1_1` are forbidden).

## 4. Application Workloads (Kubernetes YAML)
- Pod/Container `securityContext`:
  - `runAsNonRoot: true`
  - `allowPrivilegeEscalation: false`
- Container `resources`: both `requests` and `limits` MUST define `cpu` and `memory`.
- Container `image`: MUST specify an explicit pinned version tag (`:latest` and untagged images are forbidden).
- Service exposure: `ClusterIP` only (`LoadBalancer` and `NodePort` are forbidden without platform exception).
