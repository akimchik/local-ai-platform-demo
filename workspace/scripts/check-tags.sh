#!/bin/sh
# check-tags.sh — Deterministic check for mandatory owner, costcenter, and env tags/labels.

if [ "$#" -eq 0 ]; then
  echo "usage: sh scripts/check-tags.sh <file> [<file> ...]" >&2
  exit 2
fi

status=0

for file in "$@"; do
  if [ ! -f "$file" ]; then
    echo "$file: NOT FOUND"
    status=1
    continue
  fi

  missing=""
  for tag in owner costcenter env; do
    if ! grep -qE "^[[:space:]]*${tag}[[:space:]]*:[[:space:]]*[^[:space:]]+" "$file"; then
      missing="$missing $tag"
    fi
  done

  if [ -n "$missing" ]; then
    echo "$file: MISSING TAGS:$missing"
    status=1
  else
    echo "$file: OK (all required tags present)"
  fi
done

exit "$status"
