#!/bin/sh
# bootstrap.sh — Prepare host Ollama (30B-A3B MoE coder + 8B fallback), .env, and runtime dirs.
# Supports --dry-run for safe preflight verification without pulling models or mutating files.

set -eu

DRY_RUN=0
WITH_FAST=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --with-fast) WITH_FAST=1 ;;
    -h|--help)
      echo "Usage: sh scripts/bootstrap.sh [--dry-run] [--with-fast]"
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

PRIMARY_MODEL="${PRIMARY_LOCAL_MODEL:-qwen3-coder:30b}"
FAST_MODEL="${FAST_LOCAL_MODEL:-llama3.1:latest}"

echo "==> Bootstrapping local-ai-platform-demo (dry_run=$DRY_RUN)"

if [ ! -f ".env" ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] Would create .env from .env.example"
  else
    cp ".env.example" ".env"
    echo "[OK] Created .env from .env.example"
  fi
else
  echo "[OK] .env already present"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] Would ensure runtime dirs: data/opencode workspace/infra/generated workspace/apps/generated workspace/reports"
else
  mkdir -p data/opencode \
    workspace/infra/generated workspace/apps/generated workspace/reports
  echo "[OK] Runtime directories ready"
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "[WARN] docker binary not found on PATH" >&2
  [ "$DRY_RUN" -eq 1 ] || exit 1
else
  echo "[OK] docker found: $(command -v docker)"
fi

if ! command -v ollama >/dev/null 2>&1; then
  echo "[WARN] ollama binary not found on PATH (install Ollama before live demo)" >&2
  [ "$DRY_RUN" -eq 1 ] || exit 1
else
  echo "[OK] ollama found: $(command -v ollama)"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] Would start Ollama with OLLAMA_HOST=0.0.0.0:11434 OLLAMA_CONTEXT_LENGTH=16384 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 OLLAMA_NUM_PARALLEL=2 OLLAMA_KEEP_ALIVE=30m (if port 11434 is down)"
  echo "[DRY-RUN] Would run: ollama pull $PRIMARY_MODEL"
  if [ "$WITH_FAST" -eq 1 ]; then
    echo "[DRY-RUN] Would run: ollama pull $FAST_MODEL"
  fi
  echo "[DRY-RUN] Would install pre-commit hooks (if .git and pre-commit are available)"
  exit 0
fi

# Start Ollama if not already reachable on localhost:11434
if ! curl --noproxy 127.0.0.1,localhost -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "==> Starting Ollama daemon with 16k laptop-safe tuning..."
  OLLAMA_HOST=0.0.0.0:11434 \
  OLLAMA_CONTEXT_LENGTH=16384 \
  OLLAMA_FLASH_ATTENTION=1 \
  OLLAMA_KV_CACHE_TYPE=q8_0 \
  OLLAMA_NUM_PARALLEL=2 \
  OLLAMA_KEEP_ALIVE=30m \
    ollama serve > data/ollama.log 2>&1 &
  sleep 3
else
  echo "[OK] Ollama already running on :11434"
  echo "[INFO] If macOS Ollama.app started it, persist 2-slot q8_0 KV caching via launchctl setenv:"
  echo "       launchctl setenv OLLAMA_FLASH_ATTENTION 1 && launchctl setenv OLLAMA_KV_CACHE_TYPE q8_0"
  echo "       launchctl setenv OLLAMA_NUM_PARALLEL 2 && launchctl setenv OLLAMA_KEEP_ALIVE 30m (then restart Ollama.app)"
fi

if ! curl --noproxy 127.0.0.1,localhost -sf http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "[FAIL] Ollama did not respond on http://127.0.0.1:11434 — check data/ollama.log or launch Ollama app." >&2
  exit 1
fi

echo "==> Pulling primary coding model ($PRIMARY_MODEL)..."
ollama pull "$PRIMARY_MODEL"

if [ "$WITH_FAST" -eq 1 ]; then
  echo "==> Pulling fast triage model ($FAST_MODEL)..."
  ollama pull "$FAST_MODEL"
fi

if [ -d ".git" ] && command -v pre-commit >/dev/null 2>&1; then
  echo "==> Installing Git pre-commit and commit-msg hooks..."
  pre-commit install --install-hooks
fi

echo
echo "[OK] Bootstrap complete. Next: make up"
