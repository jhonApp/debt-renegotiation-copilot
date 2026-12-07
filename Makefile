# Targets assume a POSIX shell (Git Bash on Windows) and Docker.
ENV_FILE ?= .env.local
export ENV_FILE
COMPOSE := docker compose --env-file $(ENV_FILE)

.PHONY: up down migrate seed ingest test test-go lint check live evals ports-check env-check

env-check:
	@test -f $(ENV_FILE) || { echo "Missing $(ENV_FILE): run 'cp .env.example $(ENV_FILE)' and edit it."; exit 1; }

# Fails with a hint if a configured host port is already taken by something else.
ports-check: env-check
	@bash scripts/ports-check.sh

up: env-check ports-check
	$(COMPOSE) up -d --build --wait
	$(MAKE) migrate seed

down: env-check
	$(COMPOSE) down

migrate: env-check
	bash db/migrate.sh

seed: env-check
	bash db/seed.sh

ingest: env-check
	set -a; . ./$(ENV_FILE); set +a; cd api && uv run python -m app.rag.ingest --docs-dir ../db/seed/docs

test: env-check
	cd api && uv run pytest ../tests -q && uv run pytest tests -q

test-go: env-check
	bash scripts/test-go.sh

lint:
	cd api && uv run ruff check app tests && uv run mypy --strict app

check: lint test test-go

live: env-check
	@grep -Eq '^OPENROUTER_API_KEY=.+' $(ENV_FILE) || { echo "OPENROUTER_API_KEY is empty in $(ENV_FILE): 'make live' needs it."; exit 1; }
	@echo "live: not implemented until RF-09"

evals: env-check
	@grep -Eq '^OPENROUTER_API_KEY=.+' $(ENV_FILE) || { echo "OPENROUTER_API_KEY is empty in $(ENV_FILE): 'make evals' needs it."; exit 1; }
	@echo "evals: not implemented until RF-12"
