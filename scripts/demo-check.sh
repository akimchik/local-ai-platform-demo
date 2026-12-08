#!/bin/sh
# demo-check.sh — Verify live local runtime endpoints (Ollama, LiteLLM, Platform MCP, OpenCode).
# Usage: sh scripts/demo-check.sh [--wait] [--attempts N] [--interval SECONDS]

set -eu

WAIT_ATTEMPTS=1
WAIT_INTERVAL=2

while [ "$#" -gt 0 ]; do
  case "$1" in
    --wait)
      WAIT_ATTEMPTS=30
      ;;
    --attempts)
      shift
      [ "$#" -gt 0 ] || { echo "Missing value for --attempts" >&2; exit 2; }
      WAIT_ATTEMPTS="$1"
      ;;
    --interval)
      shift
      [ "$#" -gt 0 ] || { echo "Missing value for --interval" >&2; exit 2; }
      WAIT_INTERVAL="$1"
      ;;
    -h|--help)
      echo "Usage: sh scripts/demo-check.sh [--wait] [--attempts N] [--interval SECONDS]"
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

OPENCODE_PORT="${OPENCODE_PORT:-4011}"
LITELLM_PORT="${LITELLM_PORT:-4000}"
MCP_PORT="${MCP_PORT:-8080}"
PW="${OPENCODE_SERVER_PASSWORD:-}"

if [ -z "$PW" ] && [ -f ".env" ]; then
  PW=$(grep '^OPENCODE_SERVER_PASSWORD=' .env | cut -d= -f2- || true)
fi
PW="${PW:-demo-local-ai-platform}"

FAIL=0

check_url() {
  label="$1"
  url="$2"
  extra="${3:-}"
  attempt=1
  code="000"
  while [ "$attempt" -le "$WAIT_ATTEMPTS" ]; do
    if [ -n "$extra" ]; then
      code=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" -u "$extra" "$url" || true)
    else
      code=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" "$url" || true)
    fi
    [ -n "$code" ] || code="000"
    if [ "$code" = "200" ]; then
      echo "[OK]   $label -> HTTP $code ($url)"
      return 0
    fi
    if [ "$attempt" -lt "$WAIT_ATTEMPTS" ] && [ "$WAIT_INTERVAL" -gt 0 ]; then
      sleep "$WAIT_INTERVAL"
    fi
    attempt=$((attempt + 1))
  done
  echo "[FAIL] $label -> HTTP $code ($url)"
  FAIL=1
}

echo "==> Checking local-ai-platform-demo services"
check_url "Ollama Host API" "http://127.0.0.1:11434/api/tags"
check_url "Platform MCP Sidecar" "http://127.0.0.1:${MCP_PORT}/health"
check_url "LiteLLM Gateway" "http://127.0.0.1:${LITELLM_PORT}/health/liveliness"
check_url "OpenCode Web & API" "http://127.0.0.1:${OPENCODE_PORT}/api/health" "opencode:${PW}"

if [ "$FAIL" -ne 0 ]; then
  echo
  echo "One or more services failed readiness checks."
  exit 1
fi

echo
echo "All services ready. Open http://localhost:${OPENCODE_PORT} (user: opencode)"
