export PATH := /opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:/usr/local/sbin:$(PATH)

.DEFAULT_GOAL := help
.PHONY: help bootstrap hooks pre-commit up down restart status logs demo-check smoke-test reset-demo eval check dry-run

help: ## Show available Make targets
	@printf "Usage: make <target>\n\n"
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

bootstrap: ## Initialize .env, start Ollama (16k ctx), and pull primary local model
	sh scripts/bootstrap.sh

hooks: ## Install local Git pre-commit and commit-msg hooks
	pre-commit install --install-hooks

pre-commit: ## Run pre-commit hooks across every tracked file
	pre-commit run --all-files --show-diff-on-failure

up: ## Build and start Platform MCP, LiteLLM gateway, and OpenCode containers
	docker compose up -d --build
	sh scripts/demo-check.sh --wait

down: ## Stop and remove running demo containers
	docker compose down

restart: ## Restart running demo containers
	docker compose restart
	sh scripts/demo-check.sh --wait

status: ## Show container status
	docker compose ps

logs: ## Tail container logs
	docker compose logs -f --tail=100

demo-check: ## Verify live host Ollama, MCP, LiteLLM, and OpenCode endpoints
	sh scripts/demo-check.sh

smoke-test: ## Build and smoke-test live containers end-to-end (without Ollama)
	sh scripts/smoke-test.sh --cleanup

reset-demo: ## Wipe generated manifests, reports, workflow.md, and MCP runtime state
	sh scripts/reset-demo.sh --yes

eval: ## Run 8-case model benchmark inside OpenCode container
	docker compose exec opencode sh scripts/run-eval.sh gateway/local-coder 8 1

check: ## Run shell lint, native Ansible syntax check, and automated unittest suite
	sh scripts/verify.sh

dry-run: ## Preview bootstrap and reset scripts without mutating files
	sh scripts/bootstrap.sh --dry-run
	sh scripts/reset-demo.sh --dry-run
