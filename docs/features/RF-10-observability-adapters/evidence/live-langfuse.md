# Live check: Langfuse wrapper with a real model (RF-10)

Test: `api/tests/observability/test_langfuse_live.py::test_generation_through_the_wrapper_with_a_real_model`
Criterion proven (live part): AC-4.

| Item | Value |
|---|---|
| Date | 2026-12-08 |
| Commit it ran against | 85aec4d (branch feat/RF-10-observability-adapters; code unchanged since a2bbf27) |
| Provider | OpenRouter, through `LangfuseLLMClient` |
| Model | `deepseek/deepseek-v4.1-flash-1017` |
| Langfuse host | `https://cloud.langfuse.com` (the default; no host parameter was set) |
| Model calls | 1 (cap 2) |
| Tokens (input / output) | 125 / 21 |
| Cost | US$ 0.00001693 (cap US$ 0.01) |
| Result | 1 passed in 6.75 s |

Approved by the owner for this run. The OpenRouter key and the two Langfuse keys came from the owner's AWS SSM
Parameter Store (SecureString) into the process environment only. They were never printed, logged or written to a
file.

## Output shown by the test (fictional input, no key, no text)

```
trace_id:   tr-live-rf10
generation: llm.complete
model:      deepseek/deepseek-v4.1-flash-1017
tokens:     (125, 21)
cost_usd:   1.693e-05
```

## What the assertions covered

- A real model call went through the wrapper and returned a non-empty response, tokens above zero and a cost above
  zero within the cap.
- `client.flush()` completed without raising.
- The wrapper never altered the response.

## Not covered

- That the generation actually appeared in the owner's Langfuse project. The test cannot read it back: the adapter
  never raises, so a successful `flush()` does not prove delivery. To see it, look for the trace id `tr-live-rf10`
  and the generation `llm.complete` in the Langfuse project of the keys used.
- The real OTLP/HTTP export (no collector), and the 5 s flush bound against a slow backend.
