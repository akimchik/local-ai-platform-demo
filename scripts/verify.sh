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

resolve_python3() {
  old_ifs="$IFS"
  IFS=":"
  for dir in $PATH /opt/homebrew/bin /usr/local/bin /usr/bin; do
    [ -n "$dir" ] || continue
    cand="$dir/python3"
    if [ -x "$cand" ] && "$cand" -c "import sys" >/dev/null 2>&1; then
      IFS="$old_ifs"
      printf '%s\n' "$cand"
      return 0
    fi
  done
  IFS="$old_ifs"
  return 1
}

echo
echo "==> Running automated test suite (tests/)..."
PYTHON_BIN=$(resolve_python3 || true)
if [ -z "$PYTHON_BIN" ]; then
  echo "[FAIL] No working python3 interpreter found on PATH." >&2
  exit 1
fi
echo "  [OK] Using Python interpreter: $PYTHON_BIN"
if [ -n "${VERIFY_TEST_TARGET:-}" ]; then
  "$PYTHON_BIN" -m unittest "$VERIFY_TEST_TARGET" -v
else
  "$PYTHON_BIN" -m unittest discover -s tests -v
fi
