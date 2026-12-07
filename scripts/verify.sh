#!/bin/sh
# verify.sh — Full pre-commit verification gate (shell syntax + Python unittest suite).

set -eu

ROOT_DIR=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
cd "$ROOT_DIR"

echo "==> Checking POSIX shell syntax on all .sh scripts..."
for script in scripts/*.sh workspace/scripts/*.sh; do
  [ -f "$script" ] || continue
  sh -n "$script"
  echo "  [OK] sh -n $script"
done

echo
echo "==> Running automated test suite (tests/)..."
python3 -m unittest discover -s tests -v
