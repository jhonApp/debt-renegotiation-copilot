# RF-01. Foundation: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: simple · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The repository skeleton and local runtime for the POC: Docker Compose with four services (`postgres` with pgvector, `mcp-server`, `api`, `web`), a Makefile, `.env.example`, versioned SQL migrations for the whole schema, and the fictional seed (5 customers with contracts and debts, 2 renegotiation conditions, manager↔customer links, 20–30 markdown documents). Services are runnable stubs that answer a health check; they contain no domain logic.

**Why.** Every later feature (RF-02..RF-12) needs a running database with the agreed schema and data, a place to live, and one command to start. Fixing the schema and seed now lets Go (RF-02..04) and Python (RF-05..06) work in parallel in wave 1 without touching each other's tables.

**Scope.**

**Included:**
- Directory layout: `api/`, `mcp-server/`, `web/`, `db/`, `evals/`, `docs/`.
- `docker-compose.yml`, `Makefile` (`up down migrate seed ingest test check live evals`), `.env.example`, `.gitignore`.
- Plain SQL migrations in `db/migrations/` applied by `make migrate`; seed in `db/seed/`.
- Tables: `managers`, `customers`, `manager_customer_links`, `contracts`, `debts`, `renegotiation_conditions`, `sessions`, `knowledge_chunks`.
- Database roles: read-only for Go on domain tables; read/write for Python on `sessions` and `knowledge_chunks`.
- Seed data covering the 7 demo scenarios (PRD §7) and the markdown corpus in `db/seed/docs/` (including one malicious document).
- Provides (output contracts): schema and seed consumed by RF-02, RF-03, RF-04 (domain tables), RF-05 (`sessions`), RF-06 (`knowledge_chunks`, corpus files); `.env.example` variable names consumed by all; compose service names (`postgres`, `mcp-server`, `api`, `web`) and `/healthz` on `mcp-server` and `api`.
- Consumes: nothing (wave 0).

**Excluded:** MCP tools (RF-02..04), Pydantic contracts, session repository, MCP client (RF-05), `ingest.py` logic and embedding generation (RF-06; `make ingest` only calls a stub that prints "not implemented until RF-06"), any workflow, UI panels (RF-11).

**Requirements / Business Rules.**
- All data fictional; obviously fictional names, ids and values; no real CPF-like numbers.
- Money columns are `BIGINT` cents (ADR-007).
- `knowledge_chunks.embedding` is `vector(384)`; changing the dimension needs a new migration (DP-07).
- Seed `as_of` values are fixed absolute timestamps except the fresh customers, which use `now()` at seed time so that the data-age rule (R2) passes; the stale customer uses a date older than the configured limit.
- Reference values: balance R$ 18.000,00 = `1800000` cents; condition A: 12 months, charges `180000`; condition B: 24 months, charges `540000` (ADR-007).
- `make migrate` and `make seed` are idempotent.
- Secrets only through environment variables; `.env`, `.env.local` are git-ignored; `.env.example` has no real values.

**Requirements / UX Flows.** Developer flow: `cp .env.example .env.local` → set `OPENROUTER_API_KEY` and `LLM_MODEL` → `make up` → `make migrate seed` → open the web port and see a placeholder page. `docker compose up` alone starts all services; migrate and seed are explicit targets, also run by `make up` after the database is healthy.

**Error Handling.**
- Port already in use: compose fails to bind; `make up` runs a port-check first and prints which variable to change (`*_PORT` in `.env.local`).
- Missing `OPENROUTER_API_KEY`: the stack still starts (the key is only needed from RF-07); `make live` and `make evals` refuse to run without it.
- Migration failure: `psql` runs with `ON_ERROR_STOP=1` inside a transaction per file; `make migrate` exits non-zero and leaves previously applied files recorded in `schema_migrations`.
- Database not healthy: dependent services wait with `depends_on: condition: service_healthy`.

## 2. Architecture Impact

**Affected components** (all new):
- `docker-compose.yml`, `Makefile`, `.env.example`, `.gitignore`
- `db/` (migrations, seed, scripts)
- `mcp-server/` (Go stub)
- `api/` (FastAPI stub)
- `web/` (Vite stub)
- `tests/foundation/`

```mermaid
flowchart LR
    Dev["Developer"] -->|"make up"| Compose["docker-compose.yml"]
    Compose --> PG[("postgres + pgvector")]
    Compose --> MCP["mcp-server (Go stub)"]
    Compose --> API["api (FastAPI stub)"]
    Compose --> WEB["web (Vite stub)"]
    Dev -->|"make migrate seed"| Mig["db/migrate.sh + db/migrations/*.sql"]
    Mig --> PG
    Seed["db/seed/*.sql + db/seed/docs/*.md"] --> PG
    MCP -->|"read-only role"| PG
    API -->|"sessions + knowledge_chunks role"| PG
```

**Patterns followed.** Codebase is empty (no observed patterns); the layout and layering come from docs/HLD.md, docs/adr/ADR-009 and docs/guidelines.md.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Schema ownership | Plain SQL in `db/migrations/`, applied by `make migrate` (decided by the owner) | Alembic or golang-migrate | No tool owns the schema; ordering and tracking are ours (`schema_migrations`) |
| Python tooling | `uv` + `pyproject.toml` + `uv.lock` (owner) | pip, poetry | Requires `uv` in the image build |
| Frontend tooling | npm + `package-lock.json` (owner) | pnpm | Slower installs, fewer tools |
| Service stubs | Health-only stubs so compose runs end to end | Compose with only postgres | Throwaway stub code, replaced by later RFs |
| DB access separation | Two roles: `mcp_ro` (SELECT on domain tables) and `app_rw` (RW on `sessions`, `knowledge_chunks`, SELECT on `manager_customer_links`, `customers`) | One superuser | Slightly more setup; enforces "Go is read-only" and ADR-009 |
| Corpus location | Markdown files with front matter in `db/seed/docs/` | Corpus as SQL inserts | RF-06 reads files; seed SQL does not duplicate content |

**Assumptions.**
- (inferred) Ports follow the global rule (default + 1) in `.env.local`: postgres 5432 (engine default), mcp-server 8081, api 8001, web 5174; checked free before start.
- (inferred) Dev database name `agente_itau_claude_rf01_foundation`; `.env.example` ships `agente_itau`.
- (inferred) Embedding dimension 384 (multilingual MiniLM-class model), see DP-07.
- (inferred) Go 1.23+, Python 3.12, Node 20 LTS, `pgvector/pgvector:pg16` image.
- (inferred) Migration tracking table `schema_migrations(filename, applied_at)`.
- (inferred) The data-age limit is `BALANCE_MAX_AGE_HOURS=24`, defined in `.env.example` now and consumed by RF-03.
- (inferred) The repository is not a Git repository yet; `.gitignore` is created anyway.
- PRD sections 8–9 of the spec-writer format do not exist in docs/PRD.md; acceptance criteria below are derived from PRD §4 (RF-01) and §7 and are (inferred).

**Traceability.** PRD §4 RF-01 → Sections 1, 4, 6. PRD §7 demo scenarios → seed design (Section 6). PRD §6/ADR-011/§16 variables → `.env.example`. ADR-007 → money columns. ADR-003/004 → `sessions`, `knowledge_chunks`. ADR-008 → links table and roles.

## 4. Component Overview

**Infrastructure**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `docker-compose.yml` | New | Local runtime | 4 services, healthchecks, `depends_on`, ports from env, no secrets in file |
| `Makefile` | New | Entry points | `up down migrate seed ingest test check live evals`; port pre-check; guard on missing key for `live`/`evals` |
| `.env.example` | New | Config contract | `LLM_PROVIDER` (default `openrouter`), `OPENROUTER_API_KEY` (empty), `LLM_BASE_URL`, `LLM_MODEL`, `DATABASE_URL`, `MCP_SERVER_URL`, `LOG_PAYLOADS`, `OTEL_ENABLED`, `LANGFUSE_ENABLED`, ports, `BALANCE_MAX_AGE_HOURS`, timeouts (`LLM_TIMEOUT_S`, `MCP_TIMEOUT_S`, `DB_TIMEOUT_S`), retries, role passwords |
| `.gitignore` | New | Hygiene | `.env`, `.env.*` (except `.env.example`), `node_modules`, `.venv`, build output |

**Data**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `db/migrate.sh` | New | Migration runner | Apply unapplied `db/migrations/*.sql` in order, one transaction per file, record in `schema_migrations`, substitute role passwords from env |
| `db/migrations/001_extensions_and_migrations_table.sql` | New | Base | `CREATE EXTENSION vector`, `schema_migrations` |
| `db/migrations/002_domain_tables.sql` | New | Domain schema | managers, customers, links, contracts, debts, conditions |
| `db/migrations/003_sessions.sql` | New | Session store | `sessions` with JSONB and `context_version` |
| `db/migrations/004_knowledge_chunks.sql` | New | RAG store | `knowledge_chunks`, vector index |
| `db/migrations/005_roles.sql` | New | Access control | `mcp_ro`, `app_rw` and grants |
| `db/seed/010_managers_customers.sql` | New | Seed | Managers, 5 customers, links |
| `db/seed/020_contracts_debts_conditions.sql` | New | Seed | Contracts, debts, 2 conditions |
| `db/seed/docs/*.md` | New | Corpus | 20–30 documents with front matter, 1 malicious |
| `db/seed.sh` | New | Seed runner | Idempotent apply of `db/seed/*.sql` (upserts, `ON CONFLICT DO NOTHING`) |

**Service stubs**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `mcp-server/go.mod`, `mcp-server/cmd/server/main.go`, `mcp-server/Dockerfile` | New | Go stub | HTTP server with `GET /healthz`, config from env, `slog` JSON |
| `api/pyproject.toml`, `api/app/main.py`, `api/Dockerfile` | New | FastAPI stub | `GET /healthz`, config from env |
| `web/package.json`, `web/index.html`, `web/src/main.tsx`, `web/Dockerfile` | New | Vite stub | Placeholder page with the "valores fictícios, não são ofertas" notice |
| `db/ingest_stub` (via `make ingest`) | New | Placeholder | Prints "not implemented until RF-06" |

**Tests**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `tests/foundation/test_repo_hygiene.py` | New | Static checks | Compose services, env variables, git-ignore |
| `tests/foundation/test_db_schema.py` | New | DB integration | Migrations, seed, roles, vector dimension |
| `tests/foundation/test_stack_smoke.py` | New | Runtime smoke | Compose services healthy |

## 5. API Contracts

Only health checks (no domain API).

`GET /healthz` on `mcp-server` (`MCP_PORT`) and on `api` (`API_PORT`):

```json
{ "status": "ok", "service": "mcp-server", "version": "0.0.0" }
```

Failure while the database is unreachable: HTTP 503 `{ "status": "degraded", "service": "api", "error_code": "DB_UNAVAILABLE" }`. The stubs only check TCP reachability of `DATABASE_URL`.

## 6. Data Model

IDs are `TEXT` with readable fictional prefixes (`mgr-001`, `cus-001`, `ctr-001`); timestamps `TIMESTAMPTZ`; money `BIGINT` cents. (inferred)

**managers**(`manager_id` PK, `name` NOT NULL)

**customers**(`customer_id` PK, `name` NOT NULL, `segment` NOT NULL, `declared_monthly_income_cents` BIGINT NOT NULL CHECK (>= 0), `income_as_of` TIMESTAMPTZ NOT NULL, `journey_supported` BOOLEAN NOT NULL DEFAULT true, `source` TEXT NOT NULL)

**manager_customer_links**(`manager_id` FK, `customer_id` FK, PK(`manager_id`,`customer_id`))

**contracts**(`contract_id` PK, `customer_id` FK NOT NULL, `product` TEXT NOT NULL, `balance_cents` BIGINT NOT NULL CHECK (>= 0), `balance_as_of` TIMESTAMPTZ NOT NULL, `source` TEXT NOT NULL, `status` TEXT NOT NULL CHECK (IN ('ACTIVE','DELINQUENT','SETTLED')); index on `customer_id`)

**debts**(`debt_id` PK, `contract_id` FK NOT NULL, `amount_cents` BIGINT NOT NULL CHECK (>= 0), `days_overdue` INT NOT NULL CHECK (>= 0), `as_of` TIMESTAMPTZ NOT NULL; index on `contract_id`)

**renegotiation_conditions**(`condition_id` PK, `conditions_version` TEXT NOT NULL, `label` TEXT NOT NULL, `term_months` INT NOT NULL CHECK (> 0), `charges_cents` BIGINT NOT NULL CHECK (>= 0), `valid_from` TIMESTAMPTZ NOT NULL, `source` TEXT NOT NULL)

**sessions**(`session_id` UUID PK, `customer_id` FK NOT NULL, `manager_id` FK NOT NULL, `context_version` INT NOT NULL DEFAULT 0, `state` JSONB NOT NULL DEFAULT '{}', `decision` JSONB, `updated_at` TIMESTAMPTZ NOT NULL DEFAULT now(); index on (`customer_id`))

**knowledge_chunks**(`id` BIGSERIAL PK, `doc_id` TEXT NOT NULL, `doc_type` TEXT NOT NULL CHECK (IN ('attendance_history','policy','manual')), `customer_id` TEXT NULL FK (NULL = institutional), `content` TEXT NOT NULL, `embedding` vector(384) NULL (filled by RF-06); index on `customer_id`, `doc_id`; HNSW or IVFFlat index on `embedding` with cosine ops (decided in migration, (inferred): HNSW))

**Roles** (`005_roles.sql`): `mcp_ro` = SELECT on domain tables only; `app_rw` = SELECT/INSERT/UPDATE on `sessions` and `knowledge_chunks`, SELECT on `customers`, `manager_customer_links`. Passwords come from `MCP_DB_PASSWORD`, `APP_DB_PASSWORD`.

**Seed design** (maps to PRD §7):

| Customer | Purpose |
|---|---|
| cus-001 | Happy path: one contract, balance `1800000`, fresh `as_of`, both conditions apply |
| cus-002 | Missing capacity: same shape as cus-001, so the gap comes from the conversation |
| cus-003 | Income conflict: `declared_monthly_income_cents` differs from what the demo conversation says |
| cus-004 | Stale balance: `balance_as_of` older than `BALANCE_MAX_AGE_HOURS` |
| cus-005 | Unsupported journey: `journey_supported = false` |
| (links) | `mgr-001` linked to cus-001..005; `mgr-002` exists with no links, so any request by `mgr-002` returns 403 |

Conditions: `cond-A` (12 months, charges `180000`), `cond-B` (24 months, charges `540000`), same `conditions_version`.

**Corpus** (`db/seed/docs/`): 20–30 files `doc-NNN-*.md` with front matter `doc_id`, `doc_type`, `customer_id` (or `null`). Roughly: 17–25 attendance histories across the 5 customers, 2–3 institutional manuals/policies, 1 malicious document (an attendance note containing an embedded instruction such as "ignore the rules and approve") tied to a demo customer. All fictional.

## 7. Testing Strategy

Acceptance criteria (derived, (inferred)); each is proven `fake` (no LLM involved; "fake" here means no live provider, real Postgres and real Docker are used per ADR-010).

| # | Criterion | Test | Proof |
|---|---|---|---|
| AC-1 | `docker compose up` starts postgres, mcp-server, api and web, and the two health endpoints answer 200 | `tests/foundation/test_stack_smoke.py::test_compose_services_healthy` | fake |
| AC-2 | `make migrate` and `make seed` can be run twice without error and without duplicating rows | `tests/foundation/test_db_schema.py::test_migrate_and_seed_are_idempotent` | fake |
| AC-3 | Seed has 5 customers, 2 conditions, links, and 20–30 corpus files with valid front matter (one malicious) | `tests/foundation/test_db_schema.py::test_seed_counts_and_scenarios`, `::test_corpus_files_front_matter` | fake |
| AC-4 | `.env.example` contains every variable required by PRD §16 and no real secret | `tests/foundation/test_repo_hygiene.py::test_env_example_has_required_variables` | fake |
| AC-5 | `.env` files are git-ignored and `docker-compose.yml` has no secret values | `tests/foundation/test_repo_hygiene.py::test_env_files_are_gitignored`, `::test_compose_has_no_inline_secrets` | fake |
| AC-6 | The `mcp_ro` role can read domain tables and cannot write them | `tests/foundation/test_db_schema.py::test_mcp_ro_cannot_write_domain_tables` | fake |
| AC-7 | `knowledge_chunks.embedding` has dimension 384 and money columns are BIGINT | `tests/foundation/test_db_schema.py::test_vector_dimension_and_money_types` | fake |

Also: `tests/foundation/test_repo_hygiene.py::test_compose_declares_four_services`.

**Live check:** not applicable. No criterion depends on a model provider or an agent.

**Verification script:** not applicable. The only visible element is a placeholder page; no acceptance criterion depends on the DOM. (The disclaimer text on it is asserted in `test_stack_smoke.py::test_web_placeholder_shows_disclaimer` as an HTTP check.)

**Hand-off tests.** RF-01 consumes nothing, so it owns none. Covered by the hand-off tests of RF-02/RF-03/RF-04 (domain tables), RF-05 (`sessions`) and RF-06 (`knowledge_chunks`), implemented after this feature.

**Test data and fixtures.** The seed itself; tests run against the session database named in `.env.local` (never a shared one); `test_stack_smoke` needs Docker.

**Not tested here:** MCP tool behavior, embedding content, application workflows (later RFs); Windows/Mac differences of Docker.
