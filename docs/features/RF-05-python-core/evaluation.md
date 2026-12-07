# Evaluation: RF-05 Python core

## Cycle 1 of 4: success
Date: 2026-12-07
Commit evaluated: 3d856cf, branch feat/RF-05-python-core, base c577693
Judging: model-assisted (complexity: complex)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `ruff check app tests` clean; `mypy --strict app` no issues in 20 files; `pytest tests -q` in api: 69 passed; `pytest ../tests -q` (foundation): 11 passed. Go suite not re-run: no Go file in the diff |
| Named tests exist and ran | pass | All 46 named tests found in collection (3 are parametrized: test_unknown_field_is_rejected, test_error_body_maps_to_typed_app_error, test_invalid_values_raise); 69 collected, 69 passed, 0 skipped or deselected |
| Test diff against the base | pass | All test files are new; no deleted or loosened test; no skip/xfail marker in api/tests |
| Architecture contracts | pass | No architecture-test configuration in the diff |
| Component Overview | pass | All 18 api/app files exist; the test files and 4 schema snapshots exist; Makefile and pyproject changed as listed |
| Live evidence | n/a | Spec declares no live check |

### Criteria
- ✓ AC-1 contracts validate and reject (test_contracts.py, 7 named tests passed)
- ✓ AC-2 Go golden JSON parses, unknown field rejected (test_go_golden_fixtures.py, passed)
- ✓ AC-3 new session v0, first save v1, round trip, decision saved (test_session_repository.py, real Postgres)
- ✓ AC-4 optimistic lock: stale conflict, two concurrent saves yield one win and one conflict, concurrent first insert (asserts exact counts and stored version)
- ✓ AC-5 session of another customer rejected on load
- ✓ AC-6 allowlist per role; client test asserts `transport.calls == []` and the mcp.call error event
- ✓ AC-7 arguments validated before the call, ids injected from CallContext
- ✓ AC-8 bounded retries, domain error not retried, error mapping, CONTRACT_VIOLATION
- ✓ AC-9 real Go server: context, NOT_AUTHORIZED, readiness READY, simulation A/B (hand-off, integration)
- ✓ AC-10 events share trace_id and common fields, JSON lines valid, forbidden keys dropped and counted
- ✓ AC-11 store keeps 200 runs, queries, metrics
- ✓ AC-12 trace_id sent by Python found in the Go container logs with tool.request and tool.response events
- ✓ AC-13 config validated; ruff and mypy --strict pass (also confirmed directly)

### Application run
- No runtime surface: the spec adds no HTTP route, page, migration or CLI. Integration tests exercised the real Postgres and the real Go server over HTTP (compose stack running).

### Gates
- security: fired; approved by the owner on 2026-12-07 (gate-approval.md Run 2, hash dcc83608...c54e2 recomputed now and equal)
- dependencies: fired; approved by the owner on 2026-12-07 (hash 344c3834...ca54b recomputed now and equal)
- schema, adr, architecture-contract: not fired
- The only change after the approved commit 9632627 is the commit that adds gate-approval.md itself.

### Findings
None.

### Soft-fails
- None. The Go suite was not re-run because the diff has no Go change.

### What I did not verify
- Behavior of consumers (RF-07, RF-08, RF-09), which own their own hand-off tests.
- Load behavior beyond the two-writer lock tests.
- The Docker image build of the api service (the implementer's smoke check was not repeated).
