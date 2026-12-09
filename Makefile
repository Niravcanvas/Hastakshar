.PHONY: up down migrate seed dev test verify

up:
	docker compose up -d --build

down:
	docker compose down

migrate:
	cd apps/api && uv run python -m app.db.migrate

seed:
	cd apps/api && uv run python -m scripts.seed

dev:
	trap 'kill 0' EXIT INT TERM; \
	(cd apps/api && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000) & \
	(cd apps/web && npm run dev) & \
	wait

test:
	cd apps/api && uv run pytest

verify:
	cd apps/api && uv run ruff check . && uv run pytest
	cd apps/web && npm run typecheck && npm run lint && npm run build
