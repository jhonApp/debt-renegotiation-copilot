# Evaluation: RF-08 Decision Worker

## Cycle 1 of 4: success
Date: 2026-12-07
Commit evaluated: d825ebb, branch feat/RF-08-decision-worker, base d76f460
Judging: model-assisted (complexity medium, a gate fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `ruff check app tests` clean; `mypy --strict app` clean (28 files); `pytest tests` in api: 153 passed, 0 skipped (includes 8 integration tests against the real Go server and Postgres); `pytest ../tests`: 11 passed (the deselect flags did not match, so test_stack_smoke and test_db_schema also ran and passed). `ruff format --check` is not part of the project lint (`Makefile`, `test_quality.py`) and was not used as a criterion. |
| Named tests exist and ran | pass | All 45 test names of the spec's Testing Strategy are present in `pytest tests/decision` (84 tests there), none skipped or deselected |
| Test diff against the base | pass | 11 test files added under api/tests/decision, none deleted or modified, no new skip or xfail |
| Architecture contracts | pass | No architecture-test configuration in the diff; the suite has no failure |
| Component Overview | pass | All 7 listed modules and all 11 listed test files exist. One extra module, `api/app/decision/events.py` (event emission), is not in the Overview; harmless |
| Live evidence | n/a | Spec: no live check (no LLM, no key) |

### Criteria
- ✓ AC-1 READY then simulation SUCCESS, persisted (test_worker.py::test_ready_calls_readiness_then_simulation_in_order, test_response.py::test_ready_success_response_shape, test_handoff_go_server.py::test_cus001_ready_and_simulation_success; the real test asserts call order, ctr-001, versions, and scenario values 165000/False and 97500/True)
- ✓ AC-2 missing capacity gives the capacity topic, no simulation (test_investigation, test_worker, test_handoff cus002; real run asserts only the readiness call was made)
- ✓ AC-3 income conflict gives a clarification topic (test_readiness_input, test_investigation, test_handoff cus003; real run asserts topic `declared_monthly_income`)
- ✓ AC-4 stale balance preserved in pending_blockers, next run re-queries (test_investigation, test_worker::test_second_run_calls_mcp_again, test_handoff cus004 x2; real run asserts the REFRESH_SYSTEM/STALE_DATA blocker and two readiness calls)
- ✓ AC-5 unsupported gives HUMAN_REFERRAL, no topics or simulation (test_response, test_worker, test_handoff cus005)
- ✓ AC-6 exhaustive routing, MCP failures at either call are controlled failures (test_routing, test_worker, test_response, test_handoff::test_unlinked_manager_gets_controlled_failure with the real NOT_AUTHORIZED)
- ✓ AC-7 catalog, dedupe with merged refs, unknown blockers to HUMAN_REVIEW, order (test_investigation.py, 5 named tests)
- ✓ AC-8 simulation request built only from state and readiness; result checked against what was sent; non-success statuses passed on with an error (test_readiness_input.py, test_simulation.py)
- ✓ AC-9 RV1..RV7 each checked in one test over crafted bad objects, and the worker falls back to CONTRACT_VIOLATION (test_response::test_validation_rejects_each_violation, test_worker::test_invalid_response_after_build_falls_back, which monkeypatches validate_response to force the branch; RV paths themselves are covered by the response test)
- ✓ AC-10 saved with the state version before return, conflict raises and returns nothing, real round trip (test_worker, test_handoff::test_decision_persisted_and_readable_by_session_repository; real test also proves a stale writer does not overwrite)
- ✓ AC-11 events share one trace_id, carry no text or amounts (test_events.py, 4 named tests)
- ✓ AC-12 only DECISION tools are called (test_worker::test_only_decision_tools_are_called; uses the real McpClient allowlist, a CONTEXT role is refused)

### Application run
- No runtime surface (no endpoint, page, migration or CLI) in this feature. The hand-off tests ran against the live compose stack (Go MCP server and Postgres, healthy) and passed.
- Verification script: not applicable (spec Section 7).
- Extra check by the evaluator: read `worker.py` in full. Simulation is reachable only through `Route.SIMULATE`, which comes only from readiness READY; the persist call runs for every outcome before return; the route `match` has an AssertionError default. No contradiction with the spec found.

### Gates
- security: fired, approved by the owner on 2026-12-07 (gate-approval.md run 2 quotes the owner line). I recomputed `git diff d76f460..HEAD -- api/app/decision | sha256sum` = 65519a24f86ec06020085b9a3bd25cd573a871894c54a50b67f2305d55d93e1d, equal to the recorded hash. HEAD is d825ebb, one docs-only commit (the gate-approval file) after the judged 5efcc3e.
- schema: not fired
- adr: not fired
- architecture-contract: not fired
- dependencies: not fired

### Findings
1. None blocking. Note: docs/STATUS.md RF-08 section header said "commit a233f41"; this cycle updates it to the evaluated commit.

### Soft-fails
- none

### What I did not verify
- The LangGraph node, routes and 403 (RF-09), fact writing by RF-07 (the `conditions_version` and `contract_id` facts are only exercised through test states and a real `get_customer_context` read), the UI (RF-11), evals (RF-12), load behavior beyond the stale-version test.
- `ruff format` conformance (the project does not enforce it; the check reports 32 files, mostly older ones, as unformatted).
