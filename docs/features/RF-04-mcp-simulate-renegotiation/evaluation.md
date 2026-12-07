# Evaluation: RF-04 MCP simulate_renegotiation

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
