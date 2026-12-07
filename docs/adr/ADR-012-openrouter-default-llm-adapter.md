# ADR-012 — OpenRouter as the default LLM adapter

Status: Accepted · Date: 2026-12-07 · Amends the default-adapter sentence of [ADR-006](ADR-006-llm-only-in-analyzer.md)

## Context
ADR-006 named Anthropic Claude as the default adapter. The owner will run the POC with an OpenRouter key, not an Anthropic key. The rest of ADR-006 (LLM only in the Analyzer, structured output, no tools, `LLMClient` port) is unchanged.

## Decision
- The default `LLMClient` adapter talks to OpenRouter through its OpenAI-compatible chat completions API (`LLM_BASE_URL`, default `https://openrouter.ai/api/v1`).
- Configuration: `LLM_PROVIDER=openrouter`, `OPENROUTER_API_KEY`, `LLM_MODEL` (an OpenRouter model id, for example a Claude model such as `anthropic/<model>`), `LLM_BASE_URL`.
- Structured output uses the JSON schema response format when the chosen model supports it; otherwise the Analyzer prompt requests JSON and Output Guardrails validate it (same 1-retry rule). The adapter reports which mode was used in `llm.call`.
- A native Anthropic adapter is not built now; the port allows adding it later with `ANTHROPIC_API_KEY`.
- The key is read only from the environment; never logged (see [security](../security.md) T6).

## Alternatives
- Native Anthropic SDK adapter: requires a key the owner does not have.
- Both adapters now: YAGNI.

## Consequences
- One HTTP adapter covers many models; switching model is a config change.
- Token and stop-reason fields are mapped from the OpenAI-style response; `llm.call` keeps the same shape.
- Model-specific behavior (JSON mode support, temperature) must be checked by the live tier ([ADR-010](ADR-010-test-levels.md)).
