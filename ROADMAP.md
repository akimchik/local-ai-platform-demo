# Roadmap — Local AI Platform Demo

Tracks engineering phases from initial local laptop POC through enterprise on-prem scale-out.

| Phase | GitHub Label | Scope | Status |
| --- | --- | --- | --- |
| **Phase 0: Foundation** | `phase:0-foundation` | MIT license, `.gitignore`, `CODEOWNERS`, issue/PR templates, CI/release pipelines, `CONTRIBUTING.md`, contract tests | Complete |
| **Phase 1: Local Runtime & Demo** | `phase:1-local-demo` | Host Ollama (`qwen2.5-coder:7b` / `qwen3:4b`), LiteLLM gateway, OpenCode 2.0 + Alpine PTY shim, 2-command Makefile bootstrap | Complete |
| **Phase 2: Dual-Agent MCP Governance** | `phase:2-mcp-governance` | `planner-reviewer` & `implementer-executor` agents, zero-dep Python 3 Platform MCP sidecar (`401`/`403`/`404`/`429`, path traversal protection, `calls.jsonl`), Bicep + K8s `policy-check.sh`, 4 modular skills, 8-case eval harness | Complete |
| **Phase 3: Enterprise Scale-Out** | `phase:3-enterprise-scaleout` | Switch LiteLLM `api_base` to central on-prem `vLLM` / private cloud GPU pool, wire real cloud/GitOps APIs behind the MCP gateway, workload identity per agent role, OpenTelemetry trace export | Planned |
