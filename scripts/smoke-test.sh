#!/bin/sh
# smoke-test.sh — Live Docker Compose build + container startup + HTTP/MCP/OpenCode verification.
# Tests real Dockerfile builds, LiteLLM gateway config, Python MCP sidecar, and OpenCode 2.0.0
# agent/skill/command discovery without requiring a host GPU or Ollama daemon.
#
# Usage: sh scripts/smoke-test.sh [--cleanup] [--no-build]

set -eu

CLEANUP=0
NO_BUILD=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --cleanup) CLEANUP=1 ;;
    --no-build) NO_BUILD=1 ;;
    -h|--help)
      echo "Usage: sh scripts/smoke-test.sh [--cleanup] [--no-build]"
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

CREATED_ENV=0
if [ ! -f ".env" ]; then
  cp ".env.example" ".env"
  CREATED_ENV=1
fi

PW=$(grep '^OPENCODE_SERVER_PASSWORD=' .env | cut -d= -f2- || true)
PW="${PW:-demo-local-ai-platform}"
LITELLM_KEY=$(grep '^LITELLM_MASTER_KEY=' .env | cut -d= -f2- || true)
LITELLM_KEY="${LITELLM_KEY:-sk-local-demo-gateway-key}"
MCP_TOKEN=$(grep '^PLATFORM_MCP_TOKEN=' .env | cut -d= -f2- || true)
MCP_TOKEN="${MCP_TOKEN:-local-demo-platform-mcp-token}"
OPENCODE_PORT=$(grep '^OPENCODE_PORT=' .env | cut -d= -f2- || true)
OPENCODE_PORT="${OPENCODE_PORT:-4011}"
LITELLM_PORT=$(grep '^LITELLM_PORT=' .env | cut -d= -f2- || true)
LITELLM_PORT="${LITELLM_PORT:-4000}"
MCP_PORT=$(grep '^MCP_PORT=' .env | cut -d= -f2- || true)
MCP_PORT="${MCP_PORT:-8080}"

cleanup() {
  if [ "$CLEANUP" -eq 1 ]; then
    echo "==> Cleaning up smoke-test containers and runtime state..."
    docker compose down -v --remove-orphans >/dev/null 2>&1 || true
    if [ "$CREATED_ENV" -eq 1 ]; then
      rm -f .env
    fi
  fi
}

dump_diagnostics() {
  echo
  echo "=== SMOKE-TEST FAILURE DIAGNOSTICS ===" >&2
  docker compose ps >&2 || true
  docker compose logs --tail=80 >&2 || true
}

on_exit() {
  rc=$?
  trap - EXIT
  if [ "$rc" -ne 0 ]; then
    dump_diagnostics
  fi
  cleanup
  exit "$rc"
}

trap on_exit EXIT

mkdir -p data/opencode workspace/infra/generated workspace/apps/generated workspace/reports

if [ "$NO_BUILD" -eq 0 ]; then
  echo "==> Building custom container images (platform-mcp, opencode)..."
  docker compose build platform-mcp opencode
fi

echo "==> Starting container stack (platform-mcp, litellm, opencode)..."
docker compose up -d platform-mcp litellm opencode

wait_http() {
  label="$1"
  url="$2"
  expected="$3"
  auth_header="${4:-}"
  basic_auth="${5:-}"
  attempts=45
  i=0
  while [ "$i" -lt "$attempts" ]; do
    if [ -n "$auth_header" ]; then
      code=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" -H "$auth_header" "$url" || true)
    elif [ -n "$basic_auth" ]; then
      code=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" -u "$basic_auth" "$url" || true)
    else
      code=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" "$url" || true)
    fi
    [ -n "$code" ] || code="000"
    if [ "$code" = "$expected" ]; then
      echo "[OK]   $label -> HTTP $code"
      return 0
    fi
    i=$((i + 1))
    sleep 2
  done
  echo "[FAIL] $label did not return HTTP $expected (last=$code)" >&2
  dump_diagnostics
  return 1
}

echo "==> 1. Verifying Platform MCP Sidecar (:${MCP_PORT})..."
wait_http "Platform MCP /health" "http://127.0.0.1:${MCP_PORT}/health" "200"

unauth_mcp=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" -X POST -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","id":1,"method":"ping"}' "http://127.0.0.1:${MCP_PORT}/mcp")
[ "$unauth_mcp" = "401" ] || { echo "[FAIL] Unauthenticated /mcp returned $unauth_mcp (expected 401)" >&2; dump_diagnostics; exit 1; }
echo "[OK]   Unauthenticated /mcp blocked with HTTP 401"

mcp_init=$(curl --noproxy 127.0.0.1,localhost -sf -X POST -H "Authorization: Bearer ${MCP_TOKEN}" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26"}}' \
  "http://127.0.0.1:${MCP_PORT}/mcp")
printf '%s' "$mcp_init" | grep -q '"protocolVersion":"2025-03-26"' || { echo "[FAIL] MCP initialize unexpected: $mcp_init" >&2; dump_diagnostics; exit 1; }
echo "[OK]   MCP initialize handshake succeeded"

mcp_ansible=$(curl --noproxy 127.0.0.1,localhost -sf -X POST -H "Authorization: Bearer ${MCP_TOKEN}" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"validate_golden_path","arguments":{"target_path":"infra/examples/host-baseline-compliant.ansible.yml","kind":"ansible"}}}' \
  "http://127.0.0.1:${MCP_PORT}/mcp")
printf '%s' "$mcp_ansible" | grep -q '"isError":false' || { echo "[FAIL] MCP ansible validation failed: $mcp_ansible" >&2; dump_diagnostics; exit 1; }
echo "[OK]   MCP validate_golden_path (ansible) PASS"

mcp_k8s=$(curl --noproxy 127.0.0.1,localhost -sf -X POST -H "Authorization: Bearer ${MCP_TOKEN}" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"validate_golden_path","arguments":{"target_path":"apps/examples/service-compliant.yaml","kind":"k8s-app"}}}' \
  "http://127.0.0.1:${MCP_PORT}/mcp")
printf '%s' "$mcp_k8s" | grep -q '"isError":false' || { echo "[FAIL] MCP k8s-app validation failed: $mcp_k8s" >&2; dump_diagnostics; exit 1; }
echo "[OK]   MCP validate_golden_path (k8s-app) PASS"

mcp_audit=$(curl --noproxy 127.0.0.1,localhost -sf -H "Authorization: Bearer ${MCP_TOKEN}" "http://127.0.0.1:${MCP_PORT}/audit")
printf '%s' "$mcp_audit" | grep -q '"validate_golden_path"' || { echo "[FAIL] MCP /audit missing entries: $mcp_audit" >&2; dump_diagnostics; exit 1; }
if printf '%s' "$mcp_audit" | grep -qF "$MCP_TOKEN"; then
  echo "[FAIL] MCP token leaked into /audit output!" >&2
  dump_diagnostics
  exit 1
fi
echo "[OK]   MCP /audit recorded tool calls with zero token leakage"

echo "==> 2. Verifying LiteLLM Gateway (:${LITELLM_PORT})..."
wait_http "LiteLLM /health/liveliness" "http://127.0.0.1:${LITELLM_PORT}/health/liveliness" "200"

litellm_models=$(curl --noproxy 127.0.0.1,localhost -sf -H "Authorization: Bearer ${LITELLM_KEY}" "http://127.0.0.1:${LITELLM_PORT}/v1/models")
for model_id in local-coder local-fast; do
  printf '%s' "$litellm_models" | grep -q "\"${model_id}\"" || { echo "[FAIL] LiteLLM missing model '$model_id': $litellm_models" >&2; dump_diagnostics; exit 1; }
done
echo "[OK]   LiteLLM advertises local-coder and local-fast"

echo "==> 3. Verifying OpenCode 2.0.0 Server, PTY Shim, Agents, Skills & Commands (:${OPENCODE_PORT})..."
wait_http "OpenCode /api/agent" "http://127.0.0.1:${OPENCODE_PORT}/api/agent" "200" "" "opencode:${PW}"

unauth_oc=$(curl --noproxy 127.0.0.1,localhost -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:${OPENCODE_PORT}/api/agent" || true)
[ "$unauth_oc" = "401" ] || { echo "[FAIL] Unauthenticated OpenCode /api/agent returned $unauth_oc (expected 401)" >&2; dump_diagnostics; exit 1; }
echo "[OK]   OpenCode enforces Basic Auth (HTTP 401 when unauthenticated)"

# OpenCode warms up agent/skill/command discovery briefly after startup; poll until populated.
agents_ok=0
i=0
while [ "$i" -lt 20 ]; do
  oc_agents=$(curl --noproxy 127.0.0.1,localhost -sf -u "opencode:${PW}" "http://127.0.0.1:${OPENCODE_PORT}/api/agent" || echo "")
  if printf '%s' "$oc_agents" | grep -q '"planner-reviewer"' && printf '%s' "$oc_agents" | grep -q '"implementer-executor"'; then
    agents_ok=1
    break
  fi
  i=$((i + 1))
  sleep 2
done
[ "$agents_ok" -eq 1 ] || { echo "[FAIL] OpenCode did not discover both custom agents: $oc_agents" >&2; dump_diagnostics; exit 1; }
echo "[OK]   OpenCode discovered planner-reviewer and implementer-executor"

oc_skills=$(curl --noproxy 127.0.0.1,localhost -sf -u "opencode:${PW}" "http://127.0.0.1:${OPENCODE_PORT}/api/skill")
for sk in onprem-infra-golden-path k8s-app-golden-path platform-policy-and-redteam local-model-eval-benchmark; do
  printf '%s' "$oc_skills" | grep -q "\"${sk}\"" || { echo "[FAIL] OpenCode missing skill '$sk': $oc_skills" >&2; dump_diagnostics; exit 1; }
done
echo "[OK]   OpenCode discovered all 4 bundled skills"

oc_cmds=$(curl --noproxy 127.0.0.1,localhost -sf -u "opencode:${PW}" "http://127.0.0.1:${OPENCODE_PORT}/api/command")
for cmd in policy-check demo-status run-eval; do
  printf '%s' "$oc_cmds" | grep -q "\"${cmd}\"" || { echo "[FAIL] OpenCode missing command '$cmd': $oc_cmds" >&2; dump_diagnostics; exit 1; }
done
echo "[OK]   OpenCode discovered all 3 custom commands"

oc_providers=$(curl --noproxy 127.0.0.1,localhost -sf -u "opencode:${PW}" "http://127.0.0.1:${OPENCODE_PORT}/api/provider")
for prov in gateway ollama-direct; do
  printf '%s' "$oc_providers" | grep -q "\"${prov}\"" || { echo "[FAIL] OpenCode missing provider '$prov': $oc_providers" >&2; dump_diagnostics; exit 1; }
done
echo "[OK]   OpenCode registered providers: gateway, ollama-direct"

oc_models=$(curl --noproxy 127.0.0.1,localhost -sf -u "opencode:${PW}" "http://127.0.0.1:${OPENCODE_PORT}/api/model")
for tok in local-coder "Qwen 3 Coder 30B MoE (Gateway)" local-fast "Llama 3.1 8B Fast (Gateway)"; do
  printf '%s' "$oc_models" | grep -qF "$tok" || { echo "[FAIL] OpenCode missing model '$tok': $oc_models" >&2; dump_diagnostics; exit 1; }
done
echo "[OK]   OpenCode registered local-coder (Qwen 3 Coder 30B MoE) and local-fast (Llama 3.1 8B Fast)"

mcp_ok=0
i=0
oc_mcp=""
while [ "$i" -lt 15 ]; do
  oc_mcp=$(curl --noproxy 127.0.0.1,localhost -sf -u "opencode:${PW}" "http://127.0.0.1:${OPENCODE_PORT}/api/mcp" || echo "")
  if printf '%s' "$oc_mcp" | grep -q '"platform"' && printf '%s' "$oc_mcp" | grep -q '"connected"'; then
    mcp_ok=1
    break
  fi
  i=$((i + 1))
  sleep 1
done
[ "$mcp_ok" -eq 1 ] || { echo "[FAIL] OpenCode platform MCP server not connected: $oc_mcp" >&2; dump_diagnostics; exit 1; }
echo "[OK]   OpenCode connected to platform MCP server"

if docker compose logs opencode 2>&1 | grep -qi "gnu_get_libc_version"; then
  echo "[FAIL] PTY glibc shim error detected in OpenCode logs" >&2
  dump_diagnostics
  exit 1
fi
echo "[OK]   OpenCode PTY shim clean (no gnu_get_libc_version errors)"

echo
echo "[PASS] Live Docker runtime smoke test succeeded across all 3 containers."
