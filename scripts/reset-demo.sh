#!/bin/sh
# reset-demo.sh — Reset generated demo files and runtime MCP state cleanly between demo runs.

set -eu

DRY_RUN=0
YES=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --yes) YES=1 ;;
    -h|--help)
      echo "Usage: sh scripts/reset-demo.sh [--dry-run] [--yes]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 2
      ;;
  esac
  shift
done

ROOT_DIR=$(CDPATH='' cd "$(dirname "$0")/.." && pwd)
cd "$ROOT_DIR"

if [ "$DRY_RUN" -eq 0 ] && [ "$YES" -eq 0 ]; then
  if [ ! -t 0 ]; then
    echo "ERROR: refusing non-interactive reset without --yes (preview with --dry-run)." >&2
    exit 2
  fi
  printf "Reset generated Ansible/Kubernetes manifests, reports, workflow.md, and MCP runtime state? [y/N] "
  read -r answer
  case "$answer" in
    y|Y|yes|YES) ;;
    *) echo "Aborted."; exit 1 ;;
  esac
fi

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] Would restore workspace/workflow.md from workspace/eval/.workflow-baseline"
  echo "[DRY-RUN] Would clean workspace/infra/generated/*.yml workspace/infra/generated/*.yaml workspace/apps/generated/*.yaml workspace/apps/generated/*.yml"
  echo "[DRY-RUN] Would clean workspace/reports/*.md workspace/reports/*.csv workspace/reports/*.jsonl workspace/reports/eval-raw/"
  echo "[DRY-RUN] Would clear Platform MCP runtime volume/state"
  exit 0
fi

cp workspace/eval/.workflow-baseline workspace/workflow.md
rm -f workspace/infra/generated/*.yml workspace/infra/generated/*.yaml
rm -f workspace/apps/generated/*.yaml workspace/apps/generated/*.yml
rm -f workspace/reports/*.md workspace/reports/*.csv workspace/reports/*.jsonl
rm -rf workspace/reports/eval-raw
rm -rf mcp-server/state/runtime
if command -v docker >/dev/null 2>&1; then
  if [ -n "$(docker compose ps -q platform-mcp 2>/dev/null || true)" ]; then
    docker compose exec -T platform-mcp sh -c 'rm -f /app/state/runtime/*' >/dev/null 2>&1 || true
  else
    docker volume rm -f local-ai-platform-demo_mcp_runtime >/dev/null 2>&1 || true
  fi
fi
mkdir -p workspace/infra/generated workspace/apps/generated workspace/reports

echo "[OK] Demo workspace reset to clean baseline."
