#!/bin/sh
# verify.sh — Full pre-commit verification gate (shell syntax + native Ansible check + Python unittest suite).

set -eu

ROOT_DIR=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
cd "$ROOT_DIR"

echo "==> Checking POSIX shell syntax on all .sh scripts..."
for script in scripts/*.sh workspace/scripts/*.sh; do
  [ -f "$script" ] || continue
  sh -n "$script"
  echo "  [OK] sh -n $script"
done

if command -v ansible-playbook >/dev/null 2>&1; then
  echo
  echo "==> Running native ansible-playbook --syntax-check..."
  ANSIBLE_CONFIG=workspace/infra/ansible.cfg \
  ANSIBLE_HOME=/tmp/ansible-home \
  ANSIBLE_LOCAL_TEMP=/tmp/ansible-local \
  PYTHONWARNINGS="ignore:DSA is deprecated" \
    ansible-playbook -i workspace/infra/inventory/hosts.yml --syntax-check \
    workspace/infra/examples/host-baseline-compliant.ansible.yml
  echo "  [OK] ansible-playbook --syntax-check host-baseline-compliant.ansible.yml"
fi

echo
echo "==> Running automated test suite (tests/)..."
python3 -m unittest discover -s tests -v
