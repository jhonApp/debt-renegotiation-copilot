# ADR-006 — LLM only in the Conversation Analyzer, behind LLMClient

Status: Accepted (default adapter amended by [ADR-012](ADR-012-openrouter-default-llm-adapter.md)) · Date: 2026-12-07

## Context
The LLM is useful to interpret free text, but must not calculate, set rates or decide readiness, and must not act.

## Decision
- The only LLM use is the **LLM Conversation Analyzer** (Context Intelligence step 7).
- It returns structured output (JSON schema, low temperature) validated by Output Guardrails (Pydantic, evidence references checked, 1 retry with the validation error, then controlled failure keeping the last valid state).
- The LLM never calls tools; deterministic code calls MCP.
- Financial values from the LLM are never official.
- Access goes through an `LLMClient` port. Default adapter: Anthropic Claude; the model comes from `LLM_MODEL`. Tests use a fake client with recorded outputs.

## Alternatives
- LLM-driven tool calling: breaks the deterministic-first principle and the security model.
- LLM for readiness or phrasing: out of scope (ADR-005).

## Consequences
- Output validation reduces but does not eliminate hallucination; we do not present it as a guarantee, we measure it with evals.
- Provider swap means one new adapter.
