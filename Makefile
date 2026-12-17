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
	@if [ -x infra/scripts/fetch_models.sh ]; then \
		./infra/scripts/fetch_models.sh; \
	else \
		echo "infra/scripts/fetch_models.sh not present yet (OPS-04)"; \
	fi

lint:
	cd backend && ruff check . && ruff format --check . && lint-imports && mypy src
	npm run typecheck

test: test-backend test-frontend

test-backend:
	cd backend && pytest

test-frontend:
	npm run typecheck && npm run build

e2e:
	@if [ -d e2e ]; then \
		npx playwright test; \
	else \
		echo "e2e/ suite not present yet (QA-01)"; \
	fi

load:
	@if [ -d infra/load ]; then \
		echo "Run load test from infra/load (QA-02)"; \
	else \
		echo "infra/load/ not present yet (QA-02)"; \
	fi

demo-reset:
	@if [ -x infra/scripts/demo_reset.sh ]; then \
		./infra/scripts/demo_reset.sh; \
	else \
		echo "infra/scripts/demo_reset.sh not present yet (OPS-05)"; \
	fi

offline:
	$(COMPOSE_DEV) --profile offline up -d --build
