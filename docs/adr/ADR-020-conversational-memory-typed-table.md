# ADR-020 — Conversational memory in a typed per-customer table, no embeddings in v1

Status: Accepted · Date: 2026-12-09 · Extends: [ADR-003](ADR-003-session-postgres-jsonb.md), [ADR-004](ADR-004-simplified-rag-python.md), [ADR-006](ADR-006-llm-only-in-analyzer.md)

## Context
Session state (ADR-003) lives in `sessions.state` and starts empty in every new session, so what a customer told a manager in an earlier conversation is lost. RF-17 lets the agent recall useful facts the customer stated before, across sessions, without mixing them with bank policy (RAG, ADR-004) or official data (MCP). The Analyzer already extracts typed facts and the Output Guardrails already prove they are grounded in the message (ADR-006). The facts worth remembering are few and typed: monthly payment capacity, declared income and renegotiation objective.

## Decision
- A new table `customer_memories` (migration 006), separate from `knowledge_chunks` and from `sessions`, keyed by `customer_id`. It stores the exact typed value, the type, the source `customer_stated`, the capture date, the session and message reference, the manager id, a status (`active`, `superseded`, `expired`), `valid_until`, `supersedes` and `diverged`. It has no free-text column: the only text value is the objective enum.
- **No embeddings in v1.** There are at most three active rows per customer and retrieval is by key, which is exact and deterministic; similarity adds nothing at that size and would cost an embedding call per turn, a model-dependent result and a fake embedder for offline tests. Embeddings would help only for free-text facts, which are the prompt-injection surface this decision refuses to store.
- Extraction is deterministic code over the facts already validated by the Output Guardrails in the same turn (source `conversation`, three keys, this message). No new LLM call, so the LLM stays only in the Analyzer. Nothing is written for a fallback turn or when the session save fails. No transcript is stored.
- Consolidation: a new key inserts; the same value renews validity; a different value inserts a new active row with `supersedes` and `diverged=true` and keeps the old row as `superseded` until retention. Replaying a message is a no-op.
- Validity per key is 90 days (capacity), 180 days (income) and 60 days (objective), `(inferred)`, business values the owner may change; expired rows are never recalled. Retention of `superseded` and `expired` rows is `MEMORY_RETENTION_DAYS=180`. This does not resolve DP-02: session facts still do not expire.
- Recall is strictly by `customer_id`, only valid active rows, only keys relevant to the request (a required fact not yet confirmed in the session, or a topic term in the message), at most three, within `MEMORY_MAX_CHARS=600` reserved before the documents.
- Memory is untrusted and hint-only. It reaches the Analyzer as `<untrusted_memory ref origin="informado_pelo_cliente" captured="date">` after the documents, with text produced only by code templates over typed values. It never enters `state.facts`, gaps, readiness input or `state.conflicts`. A value present only in memory fails the existing `VALUE_NOT_IN_TEXT` check, and a memory ref is not valid evidence. If the remembered income differs from the MCP income beyond the existing tolerance, the label says the official value prevails (without revealing it) and the event counts it. MCP values and RAG policies always prevail.
- Failures: recall and write errors are swallowed, an event with a code and counts only is emitted, and the MCP, RAG and LLM flow continues. Events never carry values or text.
- Deletion and retention: physical `DELETE` by customer or by key, and a purge past retention, through `python -m app.memory.cli`. No HTTP endpoint and no `deleted` status, so the API contract does not change and erasure really removes the data.
- Flag `MEMORY_ENABLED=false` by default; off means the service is not built and prompt, events and state are byte-identical. The system prompt gets one extra rule paragraph only when a memory block exists.
- Access: `app_rw` has table grants, `mcp_ro` has none, so the Go server and the MCP contract are untouched. Isolation is by `customer_id` in every query and is proven with two-customer tests; there is no row-level security, consistent with the rest of the schema.
- **Before the flag is activated outside tests, the RF-12 evals must be run with `MEMORY_ENABLED=true`** and compared with the baseline, because the prompt changes when memory blocks are present.

## Alternatives
- Extend the `sessions` JSONB: per session, no query by customer across sessions, no status or validity per fact.
- Reuse `knowledge_chunks`: its filter `customer_id = :id OR customer_id IS NULL` would mix customer statements with the global documentary collection.
- A table with a `vector` column and similarity search: justified only for free-text facts (DP-08); costs an embedding call, nondeterminism and more tests, for no gain on three typed keys.
- A new LLM extraction call: breaks the "LLM only in the Analyzer, no extra surface" rule for no gain, since the validated facts already exist.
- Prefill memories as unconfirmed session facts or as state conflicts: would let stored statements influence readiness and change the response contract; deferred until a manager can confirm them.

## Consequences
- The agent recalls what the customer said before, with origin and date, and cannot be steered by it: stored values are typed, rendered by templates and grounded in earlier guardrail checks.
- Limitations: no recall of paraphrases or free-text observations (trigger to revisit recorded as DP-08); the manager does not see memories in the UI; deletion needs operator access; validity and retention numbers are defaults; stale or wrong customer statements are bounded only by validity and correction.
- Customer financial statements are personal data: the table is a new place that holds them (security gate, `docs/security.md`), covered by retention and deletion, never by events or by `LOG_PAYLOADS`.
- Parallel work: implementation follows the RF-16 merge because both edit `api/app/composition.py`.
