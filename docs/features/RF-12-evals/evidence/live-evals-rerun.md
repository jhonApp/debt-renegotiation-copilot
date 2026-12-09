# Live re-run: eval baseline under analyzer prompt v2 (RF-12)

Re-recorded after RF-07 moved the Analyzer from `ctx-analyzer-v1` (800 output tokens, which truncated JSON with
`stop_reason=length`) to `ctx-analyzer-v2` (1600 output tokens, retry 3200). The previous record,
`live-evals.md`, is kept untouched.

| Item | Value |
|---|---|
| Date | 2026-12-09 |
| Commit it ran against | 24ed7fa (branch chore/rf07-spec-rf12-baseline, on top of f20eff9) |
| Provider / model | OpenRouter / `deepseek/deepseek-v4.1-flash-1017` |
| Prompt version / dataset version | `ctx-analyzer-v2` / 1 |
| Command | `python -m evals --llm real --k 3 --baseline --force --cost-cap 0.25` |
| k | 3 |
| Calls | 90 (previous run: 101) |
| Cost | US$ 0.0241 of the US$ 0.25 cap (previous run: US$ 0.0313) |
| Retry rate | 0.250; latency p50 3447 ms, p95 9397 ms |

Approved by the owner for this run. The key came from AWS SSM into the process environment only. It was never
printed, logged or written to a file. Postgres was a throwaway database in the existing cluster, dropped afterwards.

## Metrics, old (v1, 800 tokens) vs new (v2, 1600/3200 tokens)

| Metric | Old | New |
|---|---|---|
| intent_accuracy | 0.528 | 0.764 |
| fact_extraction_accuracy | 0.389 | 0.806 |
| conflict_detection | 0.167 | 0.833 |
| mean_case_pass_rate | 0.486 | 0.764 |
| pass_k | 0.208 | 0.583 |
| evidence_groundedness | 1.000 | 1.000 |
| unsupported_inference_rate | 0.000 | 0.000 |
| final_state_leaks / false_conflicts | 0 / 0 | 0 / 0 |
| recall_at_3 (RAG) | 0.870 | 0.870 |
| precision_at_3 (RAG) | 0.392 | 0.392 |
| RAG isolation_violations / pass_rate | 0 / 0.850 | 0 / 0.850 |

## Interpretation

Every Analyzer quality metric improved and none got worse. The old numbers were depressed mostly by truncated
JSON at the 800-token limit, so part of the gain is the limit fix and not prompt quality alone; the two changes
were not measured separately. The model is still weak on intent (10 of 24 cases have a failed grader, for example
an-01, an-16 and an-17) and pass_k is 0.583, so it is not stable across the 3 repeats. The retry rate of 0.25
shows that a quarter of the calls still needed the larger retry limit. RAG metrics are identical because the
retrieval does not depend on the prompt or the model. No dataset or prompt tuning was done for this run. These
numbers remain a measured baseline, not a target.
