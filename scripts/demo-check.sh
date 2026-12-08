#!/bin/sh
# demo-check.sh — Verify live local runtime endpoints (Ollama, LiteLLM, Platform MCP, OpenCode).

set -eu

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
  if [ -n "$extra" ]; then
    code=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" -u "$extra" "$url" || true)
  else
    code=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" "$url" || true)
  fi
  [ -n "$code" ] || code="000"
  if [ "$code" = "200" ]; then
    echo "[OK]   $label -> HTTP $code ($url)"
  else
    echo "[FAIL] $label -> HTTP $code ($url)"
    FAIL=1
  fi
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
