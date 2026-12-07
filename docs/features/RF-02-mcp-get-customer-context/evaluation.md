# Evaluation: RF-02 MCP get_customer_context

## Cycle 1 of 4: success
Date: 2026-12-07
Commit evaluated: 7a89cb5, branch feat/RF-02-mcp-get-customer-context, base b9c1743 (merge-base with feat/RF-01-foundation)
Judging: model-assisted (medium complexity, two gates fired)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Full suite (lint, typecheck, tests) | pass | `bash scripts/test-go.sh -v`: go vet clean, all Go packages ok with `-tags integration` (golang:1.25 container, role mcp_ro), exit 0. `.venv pytest tests/foundation`: 11 passed |
| Named tests exist and ran | pass | All spec/plan-named tests, plus TestErrorResult_Shape and DBFailure_ReturnsInternal, appear as PASS in the verbose output; no SKIP |
| Test diff against the base | pass | Diff base..HEAD over tests: only 6 new Go test files (659 insertions), no deletions, no skip markers |
| Architecture contracts | pass | No architecture-test configuration in the diff |
| Component Overview | pass | All listed files exist (plus extra internal/mcptools/result.go) |
| Live evidence | n/a | Spec: no live check |

### Criteria
- ✓ AC-1 linked manager receives full context with as_of and source (mcptools::TestGetCustomerContext_Authorized_ReturnsFullContext, customer::TestService_GetContext_AssemblesContext, repository::TestIntegration_LoadContext_Cus001; real /mcp call cus-001/mgr-001 returned profile, contract, debts, conditions with as_of/source/ages)
- ✓ AC-2 unlinked manager or unknown customer gets NOT_AUTHORIZED (authz::TestCheck, mcptools::..._NotLinked_..., ..._UnknownCustomer_..., repository::TestIntegration_IsLinked_Mgr002Denied; real calls for mgr-002 and an unknown customer both NOT_AUTHORIZED)
- ✓ AC-3 bad arguments return INVALID_ARGS (mcptools::TestGetCustomerContext_InvalidArgs; real call with malformed trace_id returned INVALID_ARGS)
- ✓ AC-4 stale data returns age without error (customer::TestService_GetContext_StaleDataReportsAgeWithoutError, repository::TestIntegration_StaleCustomerCus004; real call cus-004 returned age 864072 s, isError false)
- ✓ AC-5 money is integer cents (mcptools::TestGetCustomerContext_MoneyIsIntegerCents with golden file)
- ✓ AC-6 same trace_id in events, no content in logs (mcptools::TestToolLogs_ShareTraceIDAndOmitContent, obs::TestLogger_CommonFields; container logs show tool.request/tool.response with equal trace_id and no names or amounts)
- ✓ AC-7 server cannot write (repository::TestIntegration_PoolCannotWrite, real mcp_ro role)
- ✓ AC-8 tools/list exposes only get_customer_context (mcptools::TestServer_ListsOnlyGetCustomerContext; real tools/list over HTTP)

### Application run
- Image built from HEAD and run as a throwaway container on the compose network, host port 18099 (own port, own container, removed afterwards). `/healthz` 200. `POST /mcp` initialize, tools/list and tools/call (cus-001 ok, mgr-002 denied, unknown customer denied, bad trace_id INVALID_ARGS, cus-004 stale age without error) matched the spec Section 5 shapes.
- No UI surface; the spec requires no verification script.

### Gates
- security: fired; approved by the owner on 2026-12-07 per the feature's gate-approval record, Run 2 (diff hash e61c3c9e... recomputed and equal)
- dependencies: fired; approved by the owner on 2026-12-07 per the same record (diff hash 99095c2e... recomputed and equal)
- schema, adr, architecture-contract: not fired

### Findings
none blocking. Observation: the spec says tests run in golang:1.23, the implementation uses golang:1.25 (go.mod 1.25.0); this was part of the approved dependencies diff.

### Soft-fails
- none

### What I did not verify
- Behaviour under concurrent load, the Python client and caller retries (out of scope, RF-05).
- Panic recovery and DB timeout paths only through unit tests, not by fault injection against the live stack.
- The already-running compose mcp-server container was not rebuilt; a fresh image from HEAD was exercised instead.
