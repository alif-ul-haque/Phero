.PHONY: up down logs migrate seed models lint test test-backend test-frontend e2e load demo-reset offline

COMPOSE := docker compose
COMPOSE_DEV := docker compose -f docker-compose.yml -f docker-compose.dev.yml

up:
	$(COMPOSE_DEV) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=100

migrate:
	$(COMPOSE) run --rm migrate

seed:
	$(COMPOSE) run --rm api python -m phero.infrastructure.db.seed

models:
	MODELS_DIR="$${MODELS_DIR:-./models}" ./infra/scripts/fetch_models.sh

lint:
	cd backend && ruff check . && ruff format --check . && lint-imports && mypy src
	npm run typecheck

test: test-backend test-frontend

test-backend:
	cd backend && pytest

test-frontend:
	npm run typecheck && npm run build

e2e:
	npm run e2e --prefix mockup

load:
	python infra/load/latency.py

demo-reset:
	@if [ -x infra/scripts/demo_reset.sh ]; then \
		./infra/scripts/demo_reset.sh; \
	else \
		echo "infra/scripts/demo_reset.sh not present yet (OPS-05)"; \
	fi

offline:
	$(COMPOSE_DEV) --profile offline up -d --build
