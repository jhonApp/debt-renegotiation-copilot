# Live check: six demo scenarios with a real model (RF-09)

Test: `api/tests/e2e/test_demo_scenarios_live.py::test_six_scenarios_with_real_model`
Criteria proven (live part): AC-1 to AC-6, AC-11 and AC-18.

| Item | Value |
|---|---|
| Date | 2026-12-08 |
| Commit it ran against | f5aadd5 (branch feat/RF-09-api-workflow) |
| Provider | OpenRouter |
| Model | `deepseek/deepseek-v4.1-flash-1017` |
| Prompt version | `ctx-analyzer-v2` (output limit 1600 tokens, retry limit 3200) |
| Tokens (input / output) | 9276 / 5155 |
| Cost | US$ 0.003189 (cap US$ 0.30) |
| Result | 1 passed in 51.28 s |

Approved by the owner for this run. The key came from the owner's AWS SSM Parameter Store (SecureString)
into the process environment only. It was never printed, logged or written to a file. The stack was the
real Go MCP server, real Postgres (`agente_itau_claude_rf09_api`) and the real RAG; only the model is live.

## Result per scenario (fictional data)

The test now fails on any unexpected status or route (it did not before this rework), and it asserts the
scenario-specific outcome: scenario 1 READY with simulation SUCCESS, scenario 3 the blocking income conflict,
scenario 4 the preserved REFRESH_SYSTEM blocker, scenario 5 a HUMAN_REFERRAL error.

| Scenario | Status | Route | Note |
|---|---|---|---|
| 1 | READY | SIMULATE | intent REDUCE_INSTALLMENT, analyzer accepted at attempt 1 |
| 2 | NOT_READY | INVESTIGATE | |
| 3 | NOT_READY | INVESTIGATE | blocking income conflict asserted by the test |
| 4 | NOT_READY | INVESTIGATE | blocker `R2:balance:STALE_DATA:REFRESH_SYSTEM`, retry used |
| 5 | UNSUPPORTED | HUMAN_REFERRAL | error HUMAN_REFERRAL, retry used |
| 6 | NOT_READY | INVESTIGATE | |

## What happened before (two earlier live runs, same model, kept for the record)

1. Prompt `ctx-analyzer-v1`, output limit 800: scenario 1 returned NOT_READY (the earlier version of the test
   reported it without failing). Cost US$ 0.0018.
2. Prompt `ctx-analyzer-v2`, output limit 800, hardened test: scenario 1 failed as designed. The diagnostic
   showed attempt 1 with `stop_reason=length` at 800 output tokens, an invalid JSON, a failed retry and the
   Analyzer fallback. Root cause: the output limit was too small for this model's structured output. The fix
   raised the limit to 1600 and made the retry use 3200.

## What the assertions covered

- Six runs through `POST /messages` with the real model and the real stack, each a valid 200 response.
- The expected status and route in every scenario, plus the scenario-specific checks above.
- Total cost within the cap.

## Not covered

- Other models, and the end-to-end UI (RF-11).
- Extraction quality over many cases: the RF-12 baseline was recorded with the old prompt and the 800 limit
  and has to be re-recorded.
