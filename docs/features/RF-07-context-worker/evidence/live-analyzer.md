# Live check: Analyzer with a real model (RF-07)

> Note (2026-12-09): this check was recorded with prompt `ctx-analyzer-v1` and the old limits (`max_output_tokens` 800 first call, 500 in the live check). The 800 limit truncated JSON (`stop_reason=length`). The current prompt (`ctx-analyzer-v2`) and limits (1600, retry 3200) are in `spec.md`. The numbers below are unchanged.

Test: `api/tests/context/test_analyzer_live.py::test_analyzer_real_model_returns_valid_output`
Criteria proven (live part): AC-4, AC-5, AC-6, AC-15.

| Item | Value |
|---|---|
| Date | 2026-12-07 |
| Commit it ran against | 3cbe192 (branch feat/RF-07-context-worker) |
| Provider | OpenRouter (OpenAI-compatible chat completions) |
| Model | `deepseek/deepseek-v4.1-flash-1017` |
| Mode reported by the adapter | `json_schema` |
| Input / output tokens | 1040 / 176 |
| Cost | US$ 0.00032496 (cap US$ 0.05) |
| Result | 1 passed in 4.07 s |

Approved by the owner for this run (cap US$ 0.05, this test only). The key came from the owner's AWS SSM
Parameter Store (SecureString) into the process environment only; it was never printed, logged or written
to a file.

## Output shown by the test (fictional input, no secrets)

```
intent:    REDUCE_INSTALLMENT
facts:     monthly_payment_capacity = 120000   (integer cents)
guardrail: accepted
tokens:    (1040, 176)
cost_usd:  0.00032496
mode:      json_schema
```

## What the assertions covered

- The response parsed into a valid `AnalysisOutput`.
- The output guardrails accepted it (value found in the text, evidence refs valid).
- Tokens were reported and the cost was greater than zero and within the cap.
- No exact text was asserted.

## Not covered

Extraction quality over many cases (RF-12) and the other three scenarios of the analyzer (the fake-LLM tests
cover them).
