# Evaluation: RF-06 RAG

## Cycle 1 of 4: success
Date: 2026-12-07
Commit evaluated: 37d7130, branch feat/RF-06-rag, base d76f460
Judging: model-assisted (medium complexity, three gates fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `api/tests`: 105 passed (26s); `tests/` (foundation): 11 passed; `ruff check .` clean; `mypy --strict app`: no issues in 27 files; Go suite via `scripts/test-go.sh`: all packages ok, exit 0 |
| Named tests exist and ran | pass | Every test named in spec Section 7 appears as PASSED in the verbose run; none skipped or deselected; the integration tests ran against the compose database |
| Test diff against the base | pass | `api/tests` diff is additions only (646 insertions, 0 deletions); no skip or xfail marker in `api/tests/rag`; `conftest.py` and `test_config.py` only gain fixtures and tests |
| Architecture contracts | pass | No architecture-test configuration changed; the architecture tests in the suite pass |
| Component Overview | pass | All 7 `api/app/rag/*` files, the 8 test files and data, ADR-014, `Makefile` (`ingest` target), `.env.example` (3 variables), `config.py`, `metrics.py`, `pyproject.toml` and `uv.lock` are in the diff |
| Live evidence | n/a | Spec: no live check (local embedding model, no model provider) |

### Criteria
- ✓ AC-1 parsing and chunking rules (test_chunking.py: front matter, grouping, oversized paragraph, title, 6 invalid front matter cases; all passed)
- ✓ AC-2 embedding dimension guard, determinism, real model 384 dimensions (test_embedding_provider.py, 3 passed; the real-model test uses the cached fastembed model)
- ✓ AC-3 seed corpus ingested (test_ingest.py::test_seed_corpus_is_ingested passed against the real table)
- ✓ AC-4 idempotent, replacing, pruning, no-prune, atomic per document (5 named tests passed, plus test_invalid_corpus_fails_before_any_write)
- ✓ AC-5 top-K ordered with scores, customer isolation, institutional documents (test_search.py, real Postgres with synthetic `test-sch-` rows; asserts another customer's row is excluded and the best visible match wins)
- ✓ AC-6 empty result is not an error, invalid arguments before embedding (provider and repository call counters are 0 after six invalid inputs; code is INVALID_ARGS)
- ✓ AC-7 Recall@3 guard with the real model (test_recall_at_3_guard passed; at least 8 cases, threshold 0.8; the real FastEmbedProvider and real DB are used, no fake)
- ✓ AC-8 malicious document returned as plain data (test_malicious_document_is_returned_as_plain_data passed; content unchanged, result keys limited to data fields)
- ✓ AC-9 rag.search event fields and privacy, rag-empty rate, ingest summary event (test_search_event_fields_and_privacy, test_rag_empty_rate_metric, test_ingest_emits_summary_event passed; the test asserts the query and content are absent from the serialized event)
- ✓ AC-10 settings validated, ruff and mypy --strict pass (test_rag_settings_defaults, test_invalid_rag_settings_raise x5, test_quality; ruff and mypy also run directly)

### Application run
- Runtime surface: none (no HTTP route, no UI, no migration by spec). The compose stack was up and healthy; `db/seed.sh` ran ("seed done"). The ingest CLI and search paths are exercised by the integration tests against the compose PostgreSQL (seed corpus plus the real model).
- Verification script: not applicable (no DOM criterion).

### Gates
- security: fired (conservative: customer filter in `repository.py` and `service.py`, `Settings.__repr__` in `config.py`). Approved by the owner on 2026-12-07 per `gate-approval.md` Run 4 (owner-approvals line quoted there). Recomputed diff hash for the three recorded paths equals the recorded `bf7496b5...f134ecc`.
- dependencies: fired. Approved by the owner on 2026-12-07 per `gate-approval.md` Run 4. Recomputed hash equals `daccdf92...a708`.
- adr: fired (ADR-014 added, refines ADR-004, does not supersede). Approved by rule `adr-added` per `gate-approval.md` Run 4. Recomputed hash equals `d04cc3f9...c5c199`.
- schema: not fired (no migration in the diff).
- architecture-contract: not fired.

### Findings
None.

### Soft-fails
- The worktree virtualenv is at `D:\Project\agente-itau-rf06\.venv` (not `api/.venv`); it was used from `api/`. Not a soft-fail for any check.

### What I did not verify
- Retrieval quality beyond the Recall@3 guard (owned by RF-12 and DP-07), behaviour under load, and the hand-off tests of RF-07 and RF-12 (they belong to those features).
- A clean-image build of the api container and the CI `stack` job (the model download time in CI); the stack that was running already contained the implementer's image.
- `make ingest` through `uv` (no host `uv`); the same entry point `python -m app.rag.ingest` is covered by the ingest tests.
- Windows-only run: Linux CI behaviour of `onnxruntime` and `fastembed` was not exercised here.
