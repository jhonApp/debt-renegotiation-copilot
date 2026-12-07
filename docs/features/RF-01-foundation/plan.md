# RF-01. Foundation: Implementation Plan

Spec: docs/features/RF-01-foundation/spec.md · Complexity: simple · Phases: 3

## Prerequisites

- No feature dependencies (wave 0); no Foundation features pending.
- Docker with Compose, Go, Python 3.12 with `uv`, Node 20 installed locally.
- Ports from the spec confirmed free right before starting (postgres 5432, 8081, 8001, 5174).
- `.env.local` created from `.env.example` with this session's database name `agente_itau_claude_rf01_foundation`; a throwaway password for the roles. No LLM key is needed in this feature.
- The folder is not yet a Git repository; the commit convention is English messages (docs/guidelines.md). Commits happen only when the owner asks.

## Phase 1: Repository skeleton, configuration and database

Goal: a Postgres with pgvector can be started and migrated to the full schema.

Covers: RF-01; AC-4, AC-5 (env part), AC-7.

1. **`.env.example` and `.gitignore`** - Define every variable listed in spec Section 4 and ignore all real env files, so configuration and secret hygiene are fixed before anything else is built.
2. **`docker-compose.yml` (postgres service) and Makefile** - Add the pgvector database with a healthcheck and the Makefile targets with the port pre-check, leaving non-database targets as clearly marked placeholders.
3. **Migrations and runner** - Write the five SQL migrations and `db/migrate.sh` as described in spec Section 6, applying each file in its own transaction and tracking it in `schema_migrations`.

Done when: `test_repo_hygiene.py::test_env_example_has_required_variables`, `::test_env_files_are_gitignored` and `test_db_schema.py::test_vector_dimension_and_money_types` pass.

## Phase 2: Fictional seed and corpus

Goal: the database and the corpus folder hold the data of all demo scenarios, and the roles enforce read-only domain access.

Covers: RF-01; AC-2, AC-3, AC-6.

4. **Seed SQL and runner** - Create managers, five customers shaped for the seven scenarios, links, contracts, debts and the two conditions, applied idempotently by `db/seed.sh` (spec Section 6, seed design).
5. **Document corpus** - Write the 20–30 short fictional markdown documents with front matter, including the institutional policies and the malicious document, in `db/seed/docs/`.
6. **Database roles and grants** - Apply the grants so `mcp_ro` cannot write domain tables and `app_rw` is limited to its tables, and point the seed and tests at the right roles.

Done when: `test_db_schema.py::test_migrate_and_seed_are_idempotent`, `::test_seed_counts_and_scenarios`, `::test_corpus_files_front_matter` and `::test_mcp_ro_cannot_write_domain_tables` pass.

## Phase 3: Runnable service stubs and end-to-end start

Goal: `docker compose up` starts all four services healthy and `make up` brings the environment to a seeded, ready state.

Covers: RF-01; AC-1, AC-5 (compose secrets part).

7. **mcp-server, api and web stubs** - Add the minimal Go, FastAPI and Vite projects with their Dockerfiles and health endpoint or placeholder page, wired into compose with healthy `depends_on` (spec Sections 4 and 5).
8. **Makefile completion and smoke checks** - Finish `up down migrate seed ingest test check`, make `ingest`, `live` and `evals` refuse politely when their feature or the key is missing, and verify the whole stack end to end.

Done when: `test_stack_smoke.py::test_compose_services_healthy`, `::test_web_placeholder_shows_disclaimer`, `test_repo_hygiene.py::test_compose_declares_four_services` and `::test_compose_has_no_inline_secrets` pass. Live check: not applicable.
