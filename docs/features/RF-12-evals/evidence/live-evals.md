# Live check: Analyzer eval with a real model (RF-12)

Criteria proven (live part): AC-10 (real-mode safety and cost cap) and AC-13 (baseline against a real provider).

| Item | Value |
|---|---|
| Date | 2026-12-08 |
| Commit it ran against | c885b39 (branch feat/RF-12-evals) |
| Provider | OpenRouter |
| Model | `deepseek/deepseek-v4.1-flash-1017` |
| Prompt version / dataset version | `ctx-analyzer-v1` / 1 |

Approved by the owner for this run. The key came from the owner's AWS SSM Parameter Store (SecureString)
into the process environment only. It was never printed, logged or written to a file.

## Run 1: baseline, `python -m evals --llm real --k 3 --baseline`

| Item | Value |
|---|---|
| Cost | US$ 0.0313 of the US$ 0.25 cap |
| Calls | 101 |
| Reports | `evals/reports/baseline.json`, `evals/reports/baseline.md` (committed) |

Analyzer (24 cases, k=3): intent_accuracy 0.528, fact_extraction_accuracy 0.389, evidence_groundedness 1.000,
unsupported_inference_rate 0.000, final_state_leaks 0, conflict_detection 0.167, false_conflicts 0,
mean_case_pass_rate 0.486, pass_k 0.208.

RAG (20 cases): recall_at_3 0.870, precision_at_3 0.392, isolation_violations 0, pass_rate 0.850.

These numbers are a measured baseline, not a target. No threshold is enforced (DP-04 and DP-07 depend on them).

## Run 2: live test, `api/tests/test_baseline_live.py::test_live_analyzer_eval_within_cap`

| Item | Value |
|---|---|
| Result | 1 passed in 182.88 s |
| Cost | US$ 0.0109 of the US$ 0.25 cap |
| Calls | 35 (k=1) |
| Latency | p50 4328 ms, p95 7945 ms |

The assertions covered a finite number for every metric, the cost within the cap, and a report without the key.

## Not covered

Quality tuning of the prompt or the model (the baseline is the starting point), the Tool Selection Accuracy and
Resolution Rate metrics (deferred to the workflow, RF-09), and any model other than the one above.
