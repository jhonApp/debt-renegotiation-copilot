# Live check: Langfuse wrapper with a real model (RF-10)

Test: `api/tests/observability/test_langfuse_live.py::test_generation_through_the_wrapper_with_a_real_model`
Criterion proven (live part): AC-4.

| Item | Value |
|---|---|
| Date | 2026-12-09 (UTC) |
| Commit it ran against | 204e8e1 (branch feat/RF-10-observability-adapters) |
| Langfuse SDK | `langfuse` 5.3.0, constructed with `base_url` (floor `>=5,<6`) |
| Provider | OpenRouter, through `LangfuseLLMClient` |
| Model | `deepseek/deepseek-v4.1-flash-1017` |
| Langfuse host | `https://us.cloud.langfuse.com` (the owner's project is in the US region) |
| Model calls | 1 (cap 2) |
| Tokens (input / output) | 125 / 21 |
| Cost | US$ 0.00003135 (cap US$ 0.01) |
| Result | 1 passed in 6.80 s |

Approved by the owner for this run. The OpenRouter key and the two Langfuse keys came from the owner's AWS SSM
Parameter Store (SecureString) into the process environment only. They were never printed, logged or written to a
file.

## Output shown by the test (fictional input, no key, no text)

```
trace_id:   tr-live-rf10
generation: llm.complete
model:      deepseek/deepseek-v4.1-flash-1017
tokens:     (125, 21)
cost_usd:   3.135e-05
```

## Delivery to Langfuse, read back through the Langfuse REST API

After the run, one read-only call to `GET /api/public/v2/observations` (the v3 traces API no longer exists on
Langfuse Cloud) returned exactly one observation in the time window of the run:

- name `llm.complete`, type `GENERATION`, level `DEFAULT`;
- model `deepseek/deepseek-v4.1-flash-1017`;
- usage input 125, output 21, total 146; total cost US$ 0.00003135;
- metadata keys `app_trace_id`, `duration_ms`, `provider`, `retries`, `stop_reason`. No prompt or output text was
  requested or read.

## History of this check (kept for the record)

1. First run, 2026-12-08, commit 85aec4d: went to `https://cloud.langfuse.com` (the EU host, the default) while
   the owner's project is in the US region. The test passed, because the adapter never raises and a successful
   `flush()` does not prove delivery. A read-back showed nothing: the generation was dropped silently.
2. Second run, 2026-12-08, same commit, US host: delivery confirmed by read-back (cost US$ 0.0000183).
3. Verification cycle 2 found that the pin `langfuse>=3,<6` admitted SDK versions without `start_observation`, and
   that a wrong host or keys give no signal. The pin became `>=5,<6`, the constructor argument became `base_url`,
   and the limits were documented. This run (third, commit 204e8e1) re-proves the changed code path.

## What the assertions covered

- A real model call went through the wrapper and returned a non-empty response, tokens above zero and a cost above
  zero within the cap, and `flush()` completed without raising. The wrapper did not alter the response.
- The generation arrived in the owner's Langfuse project with the expected model, usage, cost and metadata
  (read-back above, done outside the test).

## Not covered

- The real OTLP/HTTP export of the OpenTelemetry observer (there is no collector).
- The 5 s flush bound against a genuinely slow backend (fakes only).
- The delivery check itself is not part of the test: it was done by hand with the owner's keys.
