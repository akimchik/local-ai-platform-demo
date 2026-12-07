#!/bin/sh
# audit-log.sh — Append a structured JSONL audit event to reports/audit.jsonl.
# Usage: sh scripts/audit-log.sh <agent> <action> <decision>

set -u

agent=${1:-}
action=${2:-}
decision=${3:-}

if [ -z "$agent" ] || [ -z "$action" ] || [ -z "$decision" ]; then
  echo "usage: sh scripts/audit-log.sh <agent> <action> <decision>" >&2
  exit 2
fi

BASE=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
mkdir -p "$BASE/reports"

escape_json() {
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr '\n\r' '  '
}

ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
printf '{"time":"%s","agent":"%s","action":"%s","decision":"%s"}\n' \
  "$ts" "$(escape_json "$agent")" "$(escape_json "$action")" "$(escape_json "$decision")" \
  >> "$BASE/reports/audit.jsonl"

echo "audit logged: $agent | $action | $decision"
