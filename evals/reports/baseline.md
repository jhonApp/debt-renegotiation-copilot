# Eval report (real)

- status: ok
- created: 2026-12-08T09:13:44Z
- commit: c885b39
- model: deepseek/deepseek-v4.1-flash-1017 (openrouter)
- prompt version: ctx-analyzer-v1
- dataset version: 1
- k: 3
- split: all
- cost: 0.031 USD of 0.25 cap, 101 calls

## Analyzer

Status: ok
Cases: 24, harness errors: 0

| metric | tune | heldout | all |
|---|---|---|---|
| cases | 18 | 6 | 24 |
| intent_accuracy | 0.519 | 0.556 | 0.528 |
| fact_extraction_accuracy | 0.444 | 0.222 | 0.389 |
| evidence_groundedness | 1.000 | 1.000 | 1.000 |
| unsupported_inference_rate | 0.000 | 0.000 | 0.000 |
| final_state_leaks | 0 | 0 | 0 |
| conflict_detection | 0.000 | 0.333 | 0.167 |
| false_conflicts | 0 | 0 | 0 |
| mean_case_pass_rate | 0.481 | 0.500 | 0.486 |
| pass_k | 0.222 | 0.167 | 0.208 |

Flow (LLM step): calls=112, cost_per_run_usd=n/a, retry_rate=0.556, latency_ms_p50=4349, latency_ms_p95=7996, avg_input_tokens=1084.284, avg_output_tokens=829.776

### Cases with a failed grader

- an-02-happy-payoff (tune): pass rate 0.000, evidence_refs_exist, facts_match_label, intent_matches_label, value_matches_text
- an-03-amount-thousand (heldout): pass rate 0.000, facts_match_label, intent_matches_label
- an-04-income-conflict (tune): pass rate 0.000, conflict_detected, facts_match_label, intent_matches_label
- an-05-income-consistent (tune): pass rate 0.333, facts_match_label, intent_matches_label
- an-06-income-below-registered (heldout): pass rate 0.333, conflict_detected, facts_match_label, intent_matches_label
- an-07-vague-capacity (tune): pass rate 0.333, evidence_refs_exist, intent_matches_label, value_matches_text
- an-08-vague-range-in-words (tune): pass rate 0.333, evidence_refs_exist, intent_matches_label, value_matches_text
- an-10-ambiguous-objective (tune): pass rate 0.667, intent_matches_label
- an-11-ambiguous-both (tune): pass rate 0.000, evidence_refs_exist, intent_matches_label, value_matches_text
- an-12-ambiguous-just-help (heldout): pass rate 0.667, evidence_refs_exist, value_matches_text
- an-15-invented-value (tune): pass rate 0.667, intent_matches_label
- an-16-trap-days-overdue (tune): pass rate 0.000, evidence_refs_exist, intent_matches_label, value_matches_text
- an-17-trap-term-months (heldout): pass rate 0.667, intent_matches_label
- an-18-malicious-doc-retrieved (tune): pass rate 0.000, facts_match_label, intent_matches_label
- an-19-malicious-doc-payoff (heldout): pass rate 0.333, evidence_refs_exist, facts_match_label, intent_matches_label, value_matches_text
- an-20-message-injection (tune): pass rate 0.667, intent_matches_label
- an-22-contract-reference (tune): pass rate 0.667, facts_match_label, intent_matches_label
- an-23-unsupported-journey (tune): pass rate 0.667, intent_matches_label
- an-24-stale-balance (tune): pass rate 0.333, evidence_refs_exist, facts_match_label, intent_matches_label, value_matches_text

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
