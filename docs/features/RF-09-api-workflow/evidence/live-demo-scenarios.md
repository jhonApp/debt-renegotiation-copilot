# Live check: six demo scenarios with a real model (RF-09)

Test: `api/tests/e2e/test_demo_scenarios_live.py::test_six_scenarios_with_real_model`
Criteria proven (live part): AC-1 to AC-6, AC-11 and AC-18.

| Item | Value |
|---|---|
| Date | 2026-12-08 |
| Commit it ran against | 06f6bd6 (branch feat/RF-09-api-workflow; no code change since dddbc86) |
| Provider | OpenRouter |
| Model | `deepseek/deepseek-v4.1-flash-1017` |
| Tokens (input / output) | 4011 / 2754 |
| Cost | US$ 0.0017936 (cap US$ 0.30) |
| Result | 1 passed in 55.30 s |

Approved by the owner for this run. The key came from the owner's AWS SSM Parameter Store (SecureString)
into the process environment only. It was never printed, logged or written to a file. The stack was the
real Go MCP server, real Postgres (`agente_itau_claude_rf09_api`) and the real RAG; only the model is live.

## Evidence printed by the test (fictional data)

| Scenario | Status | Route |
|---|---|---|
| 1 | NOT_READY | INVESTIGATE |
| 2 | NOT_READY | INVESTIGATE |
| 3 | NOT_READY | INVESTIGATE |
| 4 | NOT_READY | INVESTIGATE |
| 5 | UNSUPPORTED | HUMAN_REFERRAL |
| 6 | NOT_READY | INVESTIGATE |

Differences against the expected content outcome, reported by the test: scenario 1 expected `READY`, got
`NOT_READY`. The assertions of the test allow a content difference (it does not assert exact text or the
status of a model-dependent scenario); the difference is reported here rather than hidden. Every run returned
a valid `DecisionResponse` with a route that matches its status.

## What the assertions covered

- Six runs through `POST /messages` with the real model and the real stack, each returning a valid response.
- The route matches the status in every scenario.
- Total cost within the cap.

## Not covered

- Why scenario 1 did not reach `READY` with this model. It was not investigated. Extraction quality over many
  cases is measured by the RF-12 evals (baseline fact extraction accuracy 0.389 with the same model), which
  is the place to look.
- Other models, and the end-to-end UI (RF-11).
