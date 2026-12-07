.PHONY: bootstrap up down restart status logs demo-check reset-demo eval check dry-run

bootstrap:
	sh scripts/bootstrap.sh

up:
	docker compose up -d --build
	sh scripts/demo-check.sh

down:
	docker compose down

restart:
	docker compose restart

status:
	docker compose ps

logs:
	docker compose logs -f --tail=100

demo-check:
	sh scripts/demo-check.sh

reset-demo:
	sh scripts/reset-demo.sh --yes

eval:
	docker compose exec opencode sh scripts/run-eval.sh gateway/local-coder 8 1

check:
	sh scripts/verify.sh

dry-run:
	sh scripts/bootstrap.sh --dry-run
	sh scripts/reset-demo.sh --dry-run
