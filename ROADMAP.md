# Roadmap — Local AI Platform Demo

Tracks engineering phases from the Option A on-prem foundation through comparison
branches and the evolution into a full local cloud-agent replacement.

| Phase | GitHub Label | Scope | Status |
| --- | --- | --- | --- |
| **Phase 0: Foundation** | `phase:0-foundation` | MIT license, `.gitignore`, `CODEOWNERS`, issue/PR templates, CI/release pipelines, `CONTRIBUTING.md`, contract tests | Complete |
| **Phase 1: Local Runtime & Demo** | `phase:1-local-demo` | Host Ollama (`qwen3-coder:30b` MoE / `llama3.1:latest`), LiteLLM gateway, OpenCode 2.0 + Alpine PTY shim, 2-command Makefile bootstrap | Complete |
| **Phase 2A: On-Prem Option A (Ansible + K8s)** | `phase:2-mcp-governance` | `planner-reviewer` & `implementer-executor` agents, zero-dep Python 3 MCP sidecar, Ansible FQCN + K8s tenant/app `policy-check.sh` + native `ansible-playbook --syntax-check`, 4 skills, 8-case eval suite | Complete (PR #2) |
| **Phase 2B/C: Architecture Alternatives** | `phase:2-mcp-governance` | Dedicated branches & benchmark comparing **Option B** (OpenTofu MinIO/Harbor/Vault + K8s) and **Option C** (Pure K8s + gVisor `RuntimeClass` + Containerfile) against Option A | Tracked (Issues #3–#5) |
| **Phase 3: True Cloud-Agent Replacement** | `phase:3-enterprise-scaleout` | Replace workshop intake simulator with real microservice + infra repo coding workflows, IDE/CLI LiteLLM drop-in guides, local reasoning tier (`vLLM` / thinking models), and optional Forgejo offline ALM | Tracked (Issue #6) |
