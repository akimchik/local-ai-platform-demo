# Changelog

All notable changes to `local-ai-platform-demo` are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Client-ready 5-beat interactive demo and field-verification runbook in `DEMO-SCRIPT.md` (single-model multi-role guidance, pre-flight checklist, copy-pasteable MCP + approval gate + Ansible code review + prompt-injection prompts, client acceptance scorecard, and troubleshooting table) enforced by `test_client_demo_runbook_references_valid_files_and_commands` in `tests/test_repo_contracts.py`.
- Pre-commit and commit-msg hook suite (`.pre-commit-config.yaml`, `make hooks`, `make pre-commit`, `scripts/bootstrap.sh`) enforcing YAML/JSON checks, whitespace/EOF/private-key/home-path hygiene, POSIX `sh -n`, Conventional Commits, and `sh scripts/verify.sh` locally and in GitHub Actions (both PRs and post-PR pushes).
- Mermaid-based High-Level Local Configuration Schema and indented tree-style `Repository Structure` in `README.md`, validated dynamically against live config files and `git ls-files` inside `tests/test_repo_contracts.py`.
- Self-documenting `make` / `make help` default target (`Makefile`) listing every operational, verification, and lifecycle command.
- Live Docker Compose runtime smoke-test script (`scripts/smoke-test.sh` / `make smoke-test`) verifying real container builds and live Platform MCP, LiteLLM, and OpenCode 2.0.0 agent/skill/command endpoints.
- GitHub Actions `runtime-smoke-test` (`ubuntu-latest`) and `macos-verify` (`macos-latest`) CI jobs gating PR merges.

### Changed
- Standardized all remaining evaluation keywords (`DECISION=approve|reject|needs-info|blocked`, `yes`/`no`/`n/a`) and `AGENTS.md` default response language to English.
- Migrated all infrastructure golden paths, examples, intakes, eval cases, skills, MCP schemas, and tests from legacy Azure/Bicep placeholders to 100% on-premise **Option A** (hardened Ansible host automation + Kubernetes multi-tenant isolation + Kubernetes application workloads).
- Added native `ansible-playbook --syntax-check` verification inside `workspace/scripts/policy-check.sh`, `scripts/verify.sh`, and `.github/workflows/ci.yml` (`ansible-core`).
- Documented single-Mac self-hosting and optional local Forgejo project management in `ARCHITECTURE.md` and updated `ROADMAP.md` with comparison and cloud-agent-replacement phases.
- Switched `local-coder` to `qwen3-coder:30b` (30B-A3B MoE, 3.3B active) and `local-fast` to `llama3.1:latest` (4.9 GB) based on live M4 throughput and native structured `tool_calls` benchmarks, and added live `/api/provider`, `/api/model`, and `/api/mcp` assertions to `scripts/smoke-test.sh`.

### Fixed
- Fixed `scripts/smoke-test.sh --cleanup` returning exit code `1` on POSIX `sh` when a local `.env` file already existed (`CREATED_ENV=0`), preserved failure exit codes in `on_exit()`, added an offline regression test in `tests/test_policy_scripts.py`, and broadened `.gitignore` to ignore untracked files/subdirectories under `workspace/reports/` while keeping `workspace/reports/.gitkeep` tracked.
- Eliminated the OpenCode auto-compaction doom loop and improved interactive KV-cache latency (`workspace/opencode.json` `default_agent: planner-reviewer`, `compaction.buffer: 2048`, `compaction.keep.tokens: 4000`, `tool_output` capped to `300` lines / `12288` bytes; `AGENTS.md` and `.opencode/agents/*.md` anti-dump guidance; `gateway/litellm_config.yaml` `keep_alive: "30m"` & `request_timeout: 300`; `scripts/bootstrap.sh` `OLLAMA_NUM_PARALLEL=2` & macOS `Ollama.app` `launchctl setenv` guidance; and `mcp-server/server.py` `BrokenPipeError`/`ConnectionResetError` disconnect guard).
- Excluded GitHub Actions' synthetic PR merge commit (`--no-merges`) from the Conventional Commits PR gate and scoped `push` triggers in `.github/workflows/ci.yml` to `main` (alongside `pull_request` targeting `main`) to eliminate duplicate PR runs.
- Hardened `Makefile` `PATH` precedence and added executable `python3` shim probing in `scripts/verify.sh` so broken `asdf`/`pyenv` shims exiting `126` never break `make check` or local `pre-commit` hooks.
- Added `litellm: condition: service_healthy` to `opencode.depends_on`, tightened `platform-mcp` and `litellm` healthcheck intervals (`3s`), and added `--wait` readiness polling to `scripts/demo-check.sh` (used by `make up` and `make restart`) to eliminate transient LiteLLM `HTTP 000` startup failures.

## [0.1.0] - 2026-12-07

### Added
- MIT `LICENSE`, `.gitignore`, `.github/CODEOWNERS`, issue templates, `.github/PULL_REQUEST_TEMPLATE.md`, `CONTRIBUTING.md`, `ROADMAP.md`, `ARCHITECTURE.md`, and `DEMO-SCRIPT.md`.
- Docker Compose local AI stack (`docker-compose.yml`) combining host Ollama (`qwen2.5-coder:7b` / `qwen3:4b`), LiteLLM gateway (`gateway/litellm_config.yaml`), OpenCode 2.0.0 with Alpine PTY shim (`docker/Dockerfile.pty`, `docker/pty-shim.c`), and a zero-dependency Python 3 Platform MCP sidecar (`mcp-server/`).
- Dual-agent control plane (`planner-reviewer` and `implementer-executor`) in `workspace/.opencode/agents/` with deny-before-allow V2 list permissions, `effect: ask` human approval gates, and slash commands (`policy-check`, `demo-status`, `run-eval`).
- Golden-path standards (`workspace/standards/platform-standards.md`), compliant/non-compliant Azure Bicep & Kubernetes YAML examples, 5 demo intakes, 8-case evaluation benchmark (`workspace/eval/`), and POSIX `sh` tooling (`policy-check.sh`, `check-tags.sh`, `audit-log.sh`, `run-eval.sh`).
- Four modular skills mirrored in `.agents/skills/` and `workspace/.opencode/skills/` (`iac-bicep-golden-path`, `k8s-app-golden-path`, `platform-policy-and-redteam`, `local-model-eval-benchmark`).
- Offline automated test suite (`tests/test_mcp_server.py`, `tests/test_policy_scripts.py`, `tests/test_repo_contracts.py`) plus GitHub Actions CI (`.github/workflows/ci.yml`) and SemVer release pipeline (`.github/workflows/release.yml`).
