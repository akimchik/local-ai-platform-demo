# On-Premise Platform & Application Engineering Standards (Option A)

All on-premise Ansible host automation, Kubernetes multi-tenant isolation manifests,
and application workloads generated in this demo MUST comply with these controls.

## 1. Mandatory Governance Metadata
Every resource, Ansible playbook (`vars:`), and Kubernetes manifest (`metadata.labels:`)
MUST declare all three fields:
- `owner` — owning team identifier (e.g. `payments-team`)
- `costcenter` — valid internal billing code (e.g. `cc-2210`); unknown or placeholder values are BLOCKED
- `env` — strictly one of `dev`, `test`, or `prod`

## 2. Naming Convention
- Pattern: `<team>-<env>-<name>`
- Lowercase ASCII letters, digits, and `-` hyphens only (no uppercase, no `_` underscores).
- Examples: `payments-test-node`, `payments-test-ns`, `logistics-dev-api`.

## 3. On-Premises Host Automation (`*.ansible.yml`)
- Non-wildcard `hosts:` (never `*` or unparameterized `all`).
- Explicit play-level `become: false` and `become_method: sudo`; escalate per-task only (`become: "{{ ansible_facts['user_id'] != 'root' }}"`).
- Native FQCN modules only (`ansible.builtin.*`, `ansible.posix.*`, `community.general.*`).
- Use `ansible_facts['...']` exclusively (never deprecated top-level `ansible_*` variables).
- Raw `shell` / `command` tasks MUST declare explicit `changed_when:`.
- Strictly forbidden: `chmod 666`, `validate_certs: false`, `verify_ssl: false`, `insecure: true`, and hardcoded credentials/secrets.

## 4. On-Premises Kubernetes Multi-Tenant Isolation (`*tenant*.yaml`)
- Must declare `kind: Namespace`, `kind: ResourceQuota` (bounded `requests`/`limits`), and `kind: NetworkPolicy` enforcing default-deny for both `Ingress` and `Egress`.

## 5. On-Premises Application Workloads (`*.yaml` / `*.yml`)
- Pod/Container `securityContext`:
  - `runAsNonRoot: true`
  - `allowPrivilegeEscalation: false`
- Container `resources`: both `requests` and `limits` MUST define `cpu` and `memory`.
- Container `image`: MUST specify an explicit pinned version tag from an internal registry (`:latest` and untagged images are forbidden).
- Service exposure: `ClusterIP` only (`LoadBalancer` and `NodePort` are forbidden without an approved ingress exception).
