.PHONY: up down migrate seed seed-dev dev test test-db verify assets-sync

up:
	docker compose up -d --build

down:
	docker compose down

migrate:
	cd apps/api && uv run --env-file ../../.env python -m app.db.migrate

seed:
	@echo "Production seeding is not needed; use 'make seed-dev' for local development fixtures."

seed-dev:
	cd apps/api && APP_ENV=development uv run python -m scripts.dev_fixtures

dev:
	trap 'kill 0' EXIT INT TERM; \
	(cd apps/api && uv run uvicorn app.main:app --env-file ../../.env --reload --host 0.0.0.0 --port 8000) & \
	(cd apps/web && npm run dev) & \
	wait

test:
	cd apps/api && uv run pytest

test-db:
	cd apps/api && TEST_DATABASE_URL="$${TEST_DATABASE_URL:-postgresql://hastakshar:hastakshar@localhost:5432/hastakshar}" uv run pytest

verify:
	cd apps/api && uv run ruff check . && uv run pytest
	cd apps/web && npm run typecheck && npm run lint && npm run build

assets-sync:
	cd apps/api && uv run $(if $(wildcard .env),--env-file ../../.env,) python ../../scripts/sync_assets.py
