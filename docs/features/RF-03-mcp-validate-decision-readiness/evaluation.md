# Evaluation: RF-03 MCP validate_decision_readiness

## Cycle 1 of 4: success
Date: 2026-12-07
Commit evaluated: 0bf49c9, branch feat/RF-03-mcp-validate-decision-readiness, base 918cbee
Judging: model-assisted (a gate fired; criteria judged one at a time from test names and results)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `db/seed.sh` then `scripts/test-go.sh -v` (go vet + `go test -tags integration`, role mcp_ro): exit 0, 139 passing test lines, 0 FAIL, 0 SKIP. Python `tests/foundation` (.venv pytest): 11 passed |
| Named tests exist and ran | pass | All 31 test names of the Testing Strategy found as `--- PASS` in the verbose output |
| Test diff against the base | pass | 6 test files, 987 insertions, 0 deletions, no new skip/xfail |
| Architecture contracts | pass | No architecture-test configuration changed |
| Component Overview | pass | All 16 listed files are in `git diff --name-only 918cbee..HEAD` (new or modified as specified) |
| Live evidence | n/a | Spec: no live check |

### Criteria
- ✓ AC-1 happy path READY, all rules PASS (TestValidateReadiness_Cus001_Ready, TestService_Validate_HappyPath, TestIntegration_Readiness_Cus001Ready pass; app run cus-001 READY)
- ✓ AC-2 missing or unconfirmed objective/capacity gives NOT_READY MISSING_FIELD/ASK_CUSTOMER (TestR4_R5_ObjectiveAndCapacity, TestValidateReadiness_Cus002_MissingCapacity, TestIntegration_Readiness_Cus002MissingCapacity pass; app run cus-002)
- ✓ AC-3 blocking conflict becomes CONTRADICTION/ASK_CUSTOMER (TestConflicts_BlockingBecomesContradiction, TestIntegration_Readiness_Cus003IncomeConflict pass)
- ✓ AC-4 stale balance STALE_DATA/REFRESH_SYSTEM, boundary in seconds (TestR2_BalanceAgeBoundary, TestService_Validate_StaleBalance, TestIntegration_ReadinessFacts_Cus004Stale, TestIntegration_Readiness_Cus004StaleBalance pass; app run cus-004)
- ✓ AC-5 unsupported journey UNSUPPORTED, no blockers, rules SKIPPED (TestService_Validate_Unsupported, TestIntegration_Readiness_Cus005Unsupported pass; app run cus-005)
- ✓ AC-6 unlinked manager, unknown customer, foreign contract give NOT_AUTHORIZED (4 named tests pass; app run mgr-002 on cus-001)
- ✓ AC-7 bad arguments give INVALID_ARGS (TestValidateReadiness_InvalidArgs passes; app run capacity -5)
- ✓ AC-8 R3 conditions version and ERROR without active conditions (TestR3_ConditionsVersion, TestService_Validate_NoActiveConditions_ReturnsError pass)
- ✓ AC-9 R1 contract resolution (TestR1_ContractResolution passes)
- ✓ AC-10 all blockers, fixed precedence, deterministic (TestEvaluate_AggregatesAllBlockers, ::StatusPrecedence, ::Deterministic pass)
- ✓ AC-11 same trace_id, rule ids in logs, no content, DB failure INTERNAL (TestValidateReadinessLogs_ShareTraceIDAndOmitContent, TestValidateReadiness_DBFailure_ReturnsInternal pass; app log lines carry no payload values)
- ✓ AC-12 both tools listed when wired, config limit, pool cannot write (TestServer_ListsBothTools, TestServer_ListsOnlyGetCustomerContext, TestLoad_BalanceMaxAge, TestIntegration_PoolCannotWrite pass; app tools/list shows both)

### Application run
- Image built from HEAD (clean tree), throwaway container `rf03-verify` on host port 8092 in the compose network with role mcp_ro; removed afterwards, compose stack untouched.
- `/healthz`: 200 ok. `tools/list`: get_customer_context and validate_decision_readiness.
- tools/call: cus-001 READY (5 PASS, ctr-001); cus-002 NOT_READY (R5 MISSING_FIELD/ASK_CUSTOMER, MISSING); cus-004 NOT_READY (R2 STALE_DATA/REFRESH_SYSTEM); cus-005 UNSUPPORTED (all SKIPPED, null contract); mgr-002 on cus-001 NOT_AUTHORIZED; capacity -5 INVALID_ARGS. All match the spec section 5 shapes.
- Logs: tool.request and tool.response share trace_id; no capacity or payload values.

### Gates
- security: fired (validate_decision_readiness.go, server.go, cmd/server/main.go). The feature's gate approval record, Run 2, has the row `approved` (owner approval line quoted there); diff hash 9d1a683f7a1293901f18df7b6002d2ed9d6293f78ed3840a218f7f6208da7154 recomputed now and equal.
- schema, adr, architecture-contract, dependencies: not fired.

### Findings
none

### Soft-fails
none

### What I did not verify
- Python client, retries, routing and Investigation Topics (RF-05, RF-08); the RF-08 consumer hand-off test does not exist yet (spec assigns it to RF-08).
- Concurrent load; the full demo scenarios end to end (RF-09).
- Log content checked by test and by a short sample, not exhaustively.
