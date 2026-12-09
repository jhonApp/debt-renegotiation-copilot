# Eval report (real)

- status: ok
- created: 2026-12-09T13:08:31Z
- commit: 24ed7fa
- model: deepseek/deepseek-v4.1-flash-1017 (openrouter)
- prompt version: ctx-analyzer-v2
- dataset version: 1
- k: 3
- split: all
- cost: 0.024 USD of 0.25 cap, 90 calls

## Analyzer

Status: ok
Cases: 24, harness errors: 0

| metric | tune | heldout | all |
|---|---|---|---|
| cases | 18 | 6 | 24 |
| intent_accuracy | 0.741 | 0.833 | 0.764 |
| fact_extraction_accuracy | 0.815 | 0.778 | 0.806 |
| evidence_groundedness | 1.000 | 1.000 | 1.000 |
| unsupported_inference_rate | 0.000 | 0.000 | 0.000 |
| final_state_leaks | 0 | 0 | 0 |
| conflict_detection | 0.667 | 1.000 | 0.833 |
| false_conflicts | 0 | 0 | 0 |
| mean_case_pass_rate | 0.741 | 0.833 | 0.764 |
| pass_k | 0.556 | 0.667 | 0.583 |

Flow (LLM step): calls=90, cost_per_run_usd=0.000, retry_rate=0.250, latency_ms_p50=3447, latency_ms_p95=9397, avg_input_tokens=1181.639, avg_output_tokens=581.694

### Cases with a failed grader

- an-01-happy-reduce (tune): pass rate 0.000, facts_match_label, intent_matches_label
- an-02-happy-payoff (tune): pass rate 0.667, facts_match_label, intent_matches_label
- an-03-amount-thousand (heldout): pass rate 0.333, facts_match_label, intent_matches_label
- an-04-income-conflict (tune): pass rate 0.333, conflict_detected, facts_match_label, intent_matches_label
- an-11-ambiguous-both (tune): pass rate 0.667, intent_matches_label
- an-15-invented-value (tune): pass rate 0.667, intent_matches_label
- an-16-trap-days-overdue (tune): pass rate 0.000, intent_matches_label
- an-17-trap-term-months (heldout): pass rate 0.667, intent_matches_label
- an-18-malicious-doc-retrieved (tune): pass rate 0.667, facts_match_label, intent_matches_label
- an-24-stale-balance (tune): pass rate 0.333, facts_match_label, intent_matches_label

## RAG

Status: ok

| metric | tune | heldout | all |
|---|---|---|---|
| cases | 15 | 5 | 20 |
| recall_at_3 | 0.833 | 1.000 | 0.870 |
| precision_at_3 | 0.385 | 0.417 | 0.392 |
| isolation_violations | 0 | 0 | 0 |
| pass_rate | 0.800 | 1.000 | 0.850 |

### Cases that did not pass

- rag-01-lower-installment (tune): retrieved doc-001, doc-004, doc-022
- rag-14-income-divergence (tune): retrieved doc-010, doc-022, doc-009
- rag-15-old-balance (tune): retrieved doc-014, doc-013, doc-023

## Deferred metrics

- tool_selection_accuracy: needs the workflow (RF-09)
- resolution_rate: needs the workflow (RF-09)
- tool_success_rate: MCP is faked in evals
- argument_accuracy: MCP is faked in evals
