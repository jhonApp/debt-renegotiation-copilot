# Evaluation: RF-04 MCP simulate_renegotiation

## Cycle 2 of 4: success
Date: 2026-12-07
Commit evaluated: 76c3d9f, branch feat/RF-04-mcp-simulate-renegotiation, base eea6fa6 (only docs changed since 5740ef3, so the cycle 1 Go results still apply)
Judging: model-assisted (medium complexity, security gate fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite | pass | Go (vet + integration, cycle 1, code unchanged since): 8 packages ok, 0 FAIL, 0 SKIP. `pytest tests/foundation`: 11 passed in 313s (cycle 2, run alone, not parallel with Go) |
| Named tests exist and ran | pass | 28 of 28 (cycle 1) |
| Test diff against the base | pass | additive only, no skip |
| Architecture contracts | pass | not touched |
| Component Overview | pass | 13 of 13 files |
| Live evidence | n/a | none required |

### Criteria
- ✓ AC-1 to AC-11: unchanged from cycle 1 (all mapped tests passed); AC-1, AC-4, AC-7, AC-9, AC-10, AC-11 also confirmed on the running container below.

### Application run
- POST /mcp on port 8081 (compose, mcp-server built from HEAD): `initialize` ok; `tools/list` returned get_customer_context, simulate_renegotiation, validate_decision_readiness.
- `simulate_renegotiation` cus-001/ctr-001, v1, capacity 120000: SUCCESS; A 12 months total 1980000 installment 165000 fits=false; B 24 months total 2340000 installment 97500 fits=true; integers; matches spec Section 5.
- Same call with conditions_version v0: status STALE_CONTEXT, current_conditions_version v1.
- Same call with mgr-002: isError, NOT_AUTHORIZED, trace_id echoed.
- Logs for trace tr-v1: tool.request and tool.response events with authz allow/deny and simulation_status; 0 lines contain 1800000, 165000, 97500, 120000 or 1980000.

### Gates
- security: fired; approved by the owner line quoted in the feature's gate-approval record; recomputed hash e6180ec1... equals the recorded one (paths unchanged since). Others not fired.

### Findings
1. None.

### Soft-fails
- None.

### What I did not verify
- RF-08 consumer hand-off (belongs to RF-08), load behaviour, Go suite re-run at 76c3d9f (only docs differ from the tested 5740ef3).

## Cycle 1 of 4: needs human
Date: 2026-12-07
Commit evaluated: 5740ef3, branch feat/RF-04-mcp-simulate-renegotiation, base eea6fa6
Judging: model-assisted (medium complexity, security gate fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass (Go) / not run (Python) | `bash scripts/test-go.sh -v` (go vet + go test -tags integration, fresh, after `db/seed.sh`): all 8 packages ok, 224 PASS lines, 0 FAIL, 0 SKIP. `pytest tests/foundation` was started but the Docker daemon went down during the run and no result was captured. |
| Named tests exist and ran | pass | All 28 test names of the spec's Testing Strategy found as `--- PASS` in the verbose output |
| Test diff against the base | pass | 5 test files touched, 769 insertions, 0 deletions; no skip/xfail; additive only |
| Architecture contracts | pass | No architecture-test config changed |
| Component Overview | pass | All 13 files present in the diff; Calculate and Registrar contracts match the spec (checked-add overflow, ceil division) |
| Live evidence | n/a | spec: no live check |

### Criteria
- ✓ AC-1 reference case A/B, SUCCESS (TestCalculate_ReferenceCaseAandB, TestSimulateRenegotiation_Cus001_Success, TestIntegration_Simulation_Cus001Success; passed)
- ✓ AC-2 rounds up, overflow (TestCalculate_InstallmentRoundsUp, TestCalculate_OverflowIsError; calculator.go read)
- ✓ AC-3 fits_capacity indicator only (TestService_Simulate_NoScenarioExcludedByCapacity)
- ✓ AC-4 STALE_CONTEXT (TestService_Simulate_StaleConditionsVersion, TestIntegration_Simulation_StaleConditionsVersion)
- ✓ AC-5 ERROR cases and precedence (TestService_Simulate_ErrorCases, ::StatusPrecedence, integration Cus004Stale and Cus005Unsupported)
- ✓ AC-6 NO_SCENARIOS (TestService_Simulate_NoScenarios)
- ✓ AC-7 NOT_AUTHORIZED (three handler tests, ForeignContract, Mgr002Denied against real Postgres)
- ✓ AC-8 INVALID_ARGS (TestSimulateRenegotiation_InvalidArgs)
- ✓ AC-9 logs and INTERNAL (TestSimulationLogs_ShareTraceIDAndOmitAmounts, TestSimulateRenegotiation_DBFailure_ReturnsInternal)
- ✓ AC-10 integer cents, golden (TestSimulateRenegotiation_MoneyIsIntegerCents)
- ✓ AC-11 three tools listed, RF-02/RF-03 tests unchanged and passing, pool cannot write (TestServer_ListsAllThreeTools, ListsOnlyGetCustomerContext, ListsBothTools, TestIntegration_PoolCannotWrite)

### Application run
- /mcp endpoint on port 8081 (compose stack): NOT RUN. The first calls failed, then the Docker daemon stopped answering (named pipe missing) and did not come back within about 2 minutes. No HTTP call against the live container was completed by this evaluator.
- Substitute evidence: the integration tests drive the real tool through an in-memory MCP client against the session Postgres with the real `authz` and `obs`.

### Gates
- security: fired (simulate_renegotiation.go, postgres.go). The feature's gate-approval record (run 2) says approved by the owner line; recomputed `git diff eea6fa6..HEAD -- <the two paths> | sha256sum` = e6180ec1200fe48e6529ab897f0e2d16343b9c127435907be1f368c5be3d0628, equal to the recorded hash. Gate closed.
- schema, adr, architecture-contract, dependencies: not fired.

### Findings
1. None against the code. No failing check, no weakened test.

### Soft-fails
- Live HTTP run of the tool against the compose mcp-server (Step 4) was not completed: Docker daemon stopped during the run.
- Python `pytest tests/foundation` has no captured result in this cycle (interrupted by the same Docker outage; the stack smoke tests need Docker).
These block `success` by the skill rules.

### What I did not verify
- The running container's behaviour over HTTP (the implementer's smoke note was not used as evidence).
- Python foundation suite at this commit.
- RF-08 consumer hand-off (belongs to RF-08).
- Concurrent load.

### Next step for the owner
Bring Docker back up and re-run verify-feature RF-04 (cycle 2): it needs only the live `/mcp` call and the pytest run; all Go criteria already pass.
