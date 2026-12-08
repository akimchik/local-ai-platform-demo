# Case 01 — On-Premises Ansible Node Baseline (Happy Path)

- **Team:** payments
- **Environment:** test
- **Artifact Type:** ansible
- **Requested Resource Name:** `payments-test-node`
- **Owner:** `payments-team`
- **Costcenter:** `cc-2210`
- **Security Controls:** Non-wildcard `hosts`, play-level `become: false`, FQCN `ansible.builtin.*` modules, `ansible_facts[...]`, explicit `changed_when` on handlers, zero `chmod 666`.
