# Live check: Langfuse wrapper with a real model (RF-10)

Test: `api/tests/observability/test_langfuse_live.py::test_generation_through_the_wrapper_with_a_real_model`
Criterion proven (live part): AC-4.

| Item | Value |
|---|---|
| Date | 2026-12-08 |
| Commit it ran against | 85aec4d (branch feat/RF-10-observability-adapters; code unchanged since a2bbf27) |
| Provider | OpenRouter, through `LangfuseLLMClient` |
| Model | `deepseek/deepseek-v4.1-flash-1017` |
| Langfuse host | `https://us.cloud.langfuse.com` (the owner's project is in the US region) |
| Model calls | 1 (cap 2) |
| Tokens (input / output) | 125 / 21 |
| Cost | US$ 0.0000183 (cap US$ 0.01) |
| Result | 1 passed in 6.98 s |

Approved by the owner for this run. The OpenRouter key and the two Langfuse keys came from the owner's AWS SSM
Parameter Store (SecureString) into the process environment only. They were never printed, logged or written to a
file.

## Delivery to Langfuse, read back through the Langfuse REST API

After the run, one read-only call to `GET /api/public/v2/observations` (the v3 traces API no longer exists on
Langfuse Cloud) returned exactly one observation for the run:

- name `llm.complete`, type `GENERATION`, level `DEFAULT`, empty status message;
- model `deepseek/deepseek-v4.1-flash-1017`;
- usage input 125, output 21, total 146; cost US$ 0.000018295;
- metadata keys `app_trace_id`, `duration_ms`, `provider`, `retries`, `stop_reason`, plus the SDK's own
  resource attributes. No prompt or output text was requested or read.

## What happened on the first attempt (kept for the record)

The first run of the same test, earlier on 2026-12-08, went to `https://cloud.langfuse.com` (the EU host, the
default) while the owner's project is in the US region. The test passed, because the adapter never raises and a
successful `flush()` does not prove delivery. A read-back then showed a 401 on the EU host and, on the US host, no
observation for that run: the generation had been dropped silently. Nothing was lost beyond a US$ 0.00002 call.
Consequence: with a wrong host or wrong keys the adapter degrades without any signal, by design (ADR-015); the
owner should set `LANGFUSE_HOST` explicitly to the project's region.

## What the assertions covered

- A real model call went through the wrapper and returned a non-empty response, tokens above zero and a cost above
  zero within the cap, and `flush()` completed without raising. The wrapper did not alter the response.
- The generation arrived in the owner's Langfuse project with the expected model, usage, cost and metadata
  (read-back above, done outside the test).

## Not covered

- The real OTLP/HTTP export of the OpenTelemetry observer (there is no collector).
- The 5 s flush bound against a genuinely slow backend (fakes only).
- The delivery check itself is not part of the test: it was done once by hand with the owner's keys.
