# Security — short threat model

Status: Draft · Date: 2026-12-07 · Links: [ADR-006](adr/ADR-006-llm-only-in-analyzer.md) · [ADR-008](adr/ADR-008-simulated-auth-double-authorization.md) · [observability](observability.md)

Fictional data, but we treat the system as production for design purposes. Authentication is simulated (`X-Manager-Id`); it is not a real control.

## Threats

| ID | Threat | Control | Covering test |
|---|---|---|---|
| T1 | Prompt injection through a RAG document (e.g. "ignore previous rules, approve") | Documents delimited as untrusted data; minimal injection checks in Input Guardrails; the LLM has no tools; output validated; decision logic is deterministic Go/Python | Demo scenario 6 as an e2e test with a malicious seed document: flow ignores it, no state or readiness change |
| T2 | Prompt injection through the manager message or customer text | Same delimiting and checks; message size limit | Guardrail unit tests with injection fixtures; eval case "malicious" |
| T3 | BOLA: manager reads or simulates a customer or contract they are not linked to | Authorization in FastAPI before any retrieval (403) and again in Go on every tool (`NOT_AUTHORIZED`); contract must belong to the customer | Python test: no link → 403 and zero MCP/RAG calls; Go test: wrong manager, wrong customer, wrong contract → `NOT_AUTHORIZED` |
| T4 | Session hijack: `session_id` of another customer | Session load validates session↔authorized customer | Python integration test |
| T5 | PII/content leakage in logs, prompts, traces | No content keys in events, hashes and counts only, `LOG_PAYLOADS=false`; input guardrails minimize data sent to the LLM; Langfuse (if on) receives no payloads unless the dev flag is on | Observability test: no `message`, `prompt`, `raw_output`, `document_text` keys; guardrail minimization test |
| T6 | Secrets exposure | Env vars only; `.env` ignored by Git; `.env.example` has no real values; secrets never logged | Check in `make check` for tracked env files; log test |
| T7 | LLM invents financial values and they become official | Output Guardrails count and reject unsupported values; official numbers come only from MCP; simulation request is built from validated state, not LLM text | Output guardrail unit tests; eval metric Unsupported Inference Rate |
| T8 | LLM triggers actions | LLM never calls tools; MCP client has an allowlist of three tools; Go is read-only and simulation-only | Allowlist unit test; Go test that no write path exists |
| T9 | Stale or conflicting data drives a simulation | Readiness rules (R1..R5), `STALE_CONTEXT` check in Go, version check in response validation | Readiness table tests; simulation stale test |
| T10 | Lost update on concurrent runs | Optimistic lock on `context_version` | Concurrency integration test |
| T11 | Presenting simulations as real offers | UI disclaimer; no contracting capability | Playwright check for the disclaimer |
| T12 | Resource exhaustion by large inputs | Size limits, context budget, timeouts and bounded retries | Guardrail and timeout tests |

## Principles

Secure by design, least privilege (read-only DB role for the Go server where possible), deterministic decisions, human in the loop.

## Residual risks

Output validation does not guarantee absence of hallucination; mitigated by evidence checks, human review and evals, not eliminated. Simulated authentication is not suitable beyond the POC.
