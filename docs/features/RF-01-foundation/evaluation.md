# Evaluation: RF-01 Foundation

## Cycle 1 of 4: success
Date: 2026-12-07
Commit evaluated: b4cd543, branch feat/RF-01-foundation, base 8f30a90
Judging: deterministic only (spec complexity simple, no live check, all fired gates approved)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `.venv/Scripts/python.exe -m pytest tests -v`: 11 passed, 0 skipped, 130s. The project defines no lint or typecheck command (`make check` = `make test`). `uv` is not installed here, so `make test` was replaced by the equivalent pytest call in the repo venv. Go and web code are compiled by the Docker build, which ran inside `test_compose_services_healthy` (`up --build --wait`). |
| Named tests exist and ran | pass | All 10 AC tests plus `test_compose_declares_four_services` and `test_web_placeholder_shows_disclaimer` ran and passed. |
| Test diff against the base | pass | `tests/` is entirely new (250 added lines); no deleted, loosened or skipped tests. |
| Architecture contracts | pass | No architecture-test configuration in the project or diff. |
| Component Overview | pass | All listed files exist. `001_extensions.sql` replaces the spec's longer file name; `schema_migrations` is created by `db/migrate.sh:15`. `make ingest` echoes the stub message in place of `db/ingest_stub`. |
| Live evidence | n/a | Spec section 7: no live check. |

### Criteria
- ✓ AC-1 compose up starts four healthy services (test_stack_smoke.py::test_compose_services_healthy; also curl: mcp-server 8081 and api 8001 `/healthz` 200 `status: ok`)
- ✓ AC-2 migrate and seed idempotent (test_db_schema.py::test_migrate_and_seed_are_idempotent; runs both scripts three times and compares row counts)
- ✓ AC-3 seed counts and corpus (test_seed_counts_and_scenarios, test_corpus_files_front_matter; 23 docs, 1 malicious)
- ✓ AC-4 .env.example complete (test_env_example_has_required_variables)
- ✓ AC-5 env files ignored, no inline secrets (test_env_files_are_gitignored, test_compose_has_no_inline_secrets)
- ✓ AC-6 mcp_ro cannot write domain tables (test_mcp_ro_cannot_write_domain_tables; asserts "permission denied" for UPDATE, DELETE, INSERT, and for sessions SELECT; app_rw also denied)
- ✓ AC-7 vector(384) and BIGINT money columns (test_vector_dimension_and_money_types)

### Application run
- mcp-server `GET /healthz`: 200 `{"service":"mcp-server","status":"ok","version":"0.0.0"}`, matches section 5.
- api `GET /healthz`: 200 `{"status":"ok","service":"api","version":"0.0.0"}`, matches section 5.
- web `GET /` on 5174: 200, placeholder page with the disclaimer. The spec requires no verification script (no DOM criterion).
- Unknown api route returns 404.

### Gates
- schema: fired, approved by the owner on 2026-12-07 (approval record Run 2, hash 784d9c1a...d900125 recomputed and equal at HEAD)
- security: fired, approved by the owner on 2026-12-07 (hash 5611f67d...c3dd54 recomputed and equal)
- dependencies: fired, approved by the owner on 2026-12-07 (hash 75bce83a...cb70b7a2 recomputed and equal)
- adr: not fired
- architecture-contract: not fired

### Findings
none

### Soft-fails
- `uv` and `go` are not installed on this machine: `make test` was not run literally (equivalent pytest invocation used), and Go was only compiled inside the Docker build.

### What I did not verify
- The 503 `DB_UNAVAILABLE` degraded response of the stubs and the Makefile port-check and missing-key guards (described in the spec, no acceptance criterion).
- A fresh `make up` on an empty database and different ports: the tests ran against the existing compose stack of this project (ports 5432, 8081, 8001, 5174) and its database.
- Docker behavior on Mac or Linux.
