# PRD — Decision Intelligence for debt renegotiation

Status: Draft · Date: 2026-12-07 · Links: [HLD](HLD.md) · [security](security.md) · [evaluation](evaluation.md) · [pending](DECISIONS-PENDING.md)

## 1. What and why

A POC that supports bank managers during individual debt renegotiation. It is **not a chatbot**. It interprets the conversation, retrieves financial data and history, separates facts from hypotheses and contradictions, finds missing mandatory information, suggests what the manager should investigate, simulates renegotiation alternatives and preserves the human decision.

Central principle: **understand before recommending**.

Business constraints:
- Fictional data only.
- No contracting, no credit approval, no money movement.
- Simulated values are not real bank offers; the UI states this.

## 2. Case requirements (non-negotiable)

1. One Go MCP server exposing domain data and capabilities.
2. One Python agent using that MCP server and an LLM.
3. Deterministic flows in the agent: not every step depends on the LLM.
4. Fictional data.
5. Free choice of LLM; default adapter OpenRouter (key from `OPENROUTER_API_KEY`, model from `LLM_MODEL`) behind an interface ([ADR-006](adr/ADR-006-llm-only-in-analyzer.md), [ADR-012](adr/ADR-012-openrouter-default-llm-adapter.md)).
6. Runs locally with the user's LLM key (`docker compose up`), ready for a 10-minute live demo.
7. No cloud services in this phase.

## 3. Architecture in one paragraph

Two logical workers, each a single LangGraph node: Context Intelligence (understands, the only LLM use) and Decision Worker (deterministic). See [HLD](HLD.md) and ADR-001..011.

## 4. Requirements

| ID | Feature | Delivers |
|---|---|---|
| RF-01 | Foundation | Repo layout, Docker Compose (postgres+pgvector, mcp-server, api, web), Makefile, `.env.example`, DB schema, seed (5 customers, contracts, debts, 2 conditions, manager links, 20–30 docs) |
| RF-02 | MCP `get_customer_context` | Go server skeleton (HTTP), authorization manager↔customer, profile/contracts/debts/conditions with `as_of` and origin, slog JSON with `trace_id` |
| RF-03 | MCP `validate_decision_readiness` | Rules R1..R5, statuses READY/NOT_READY/ERROR/UNSUPPORTED, structured blockers |
| RF-04 | MCP `simulate_renegotiation` | Business rule validation, int64-cents calculator, scenarios A/B, `fits_capacity`, STALE_CONTEXT |
| RF-05 | Python core | Pydantic contracts (versioned), `SessionRepository` (JSONB, optimistic lock), single MCP client with tool allowlist, `Observer` + debug endpoints store |
| RF-06 | RAG | `EmbeddingProvider`, `ingest.py`, `knowledge_chunks`, top-3 vector search with customer filter |
| RF-07 | Context Intelligence Worker | Steps 1–9: session, structured, RAG, builder, validator, input guardrails, `LLMClient` + Analyzer, output guardrails, consolidate/persist |
| RF-08 | Decision Worker | Readiness call, routing, Investigation Topics, simulation request/validation, Response Builder/Validation, persist decision |
| RF-09 | API + workflow | FastAPI (`X-Manager-Id`, 403 before retrieval), LangGraph wiring, `/debug/*`, end-to-end demo scenarios |
| RF-10 | Observability adapters (optional) | OpenTelemetry and Langfuse adapters, off by default |
| RF-11 | Manager Workspace | React panels: conversation, context/evidence, topics, scenarios (disclaimer), human review, optional debug timeline |
| RF-12 | Evals | Dataset, code graders, metrics, `make evals`, reports |
| RF-13 | Manager Workspace visual redesign | The RF-11 screen restyled to the Claude Design prototype, with no change to API, contracts, rules or behaviour (ADR-016 stays): design tokens (orange `#FF6A13` as action colour only, warm off-white panels, graphite text, blue only for the ✦ mark and the focus ring), self-hosted Hanken Grotesk `.woff2` in `web/public/fonts` (OFL, no npm package, no third-party request), desktop 1440 (3 columns) and tablet 1024 (2 columns) layouts, status chip, rule donut, capacity pill bar and timeline bars derived only from data the API already returns, WCAG AA contrast (at least 4.5:1) and icon plus text on every state; seeded names, real rule names and the 60 s timeout stay, none of the prototype's sample data is copied; a `playwright-cli` script (headless) captures the 8 states plus debug at 1440 and 1024 and asserts tokens, font and contrast; the 87 RF-11 web tests stay green |
| RF-14 | Evals sync to Langfuse (optional) | Optional step of `make evals`, on only with `LANGFUSE_ENABLED=true`: upserts the RF-12 dataset cases to a Langfuse dataset (by case id) and sends each run's per-case scores as an experiment run, so prompt versions can be compared in the Langfuse UI. The repo JSONL stays the source of truth (held-out hash, offline replay in CI unchanged); nothing is ever written back from Langfuse; with the flag off, behaviour and `baseline.json` are identical to RF-12 |
| RF-15 | Manager Workspace prototype fidelity | Brings the RF-13 screen to the shape of the Claude Design prototype archived in `docs/design/manager-workspace/` (measured gap in `fidelity-gap.md`), with no change to API, contracts, rules or behaviour (ADR-016 stays) and the deliberate differences kept: component by component (page frame, header controls, conversation bubble, review options, status chip and donut, rule rows, fact cards, scenario cards and capacity bar, pending items and topics, section headings, debug footer, 403 screen), raw codes and enums shown as pt-BR copy (for example `REDUCE_INSTALLMENT`, `balance:ctr-001`, `MISSING_FIELD`, `(PASS)`), and a verification that renders the prototype and the product with `playwright-cli` and compares measured geometry, type and colour element by element within stated tolerances, so fidelity is proven by numbers and not by a checklist; the RF-11 and RF-13 web tests stay green, and a test is edited only where the markup it selects changes with the design |
| RF-16 | Langfuse step-level tracing (optional) | With `LANGFUSE_ENABLED=true`, each manager turn becomes one Langfuse trace that shows what the agent did in every step, not only the model call: a root trace per turn with the turn input and result, the Langfuse `session_id` set from the conversation so a whole conversation is one session, and one child span per graph node, MCP tool call, retrieval (RAG), readiness rule evaluation and simulation, each with duration, status, error code and a short input and output summary, plus the existing model generation nested under its step (ADR-015 extended). Content follows `LOG_PAYLOADS` (summaries and ids only when it is off; ids stay pseudonymized, personal data masked, never a key), a backend failure never changes the response, and with the flag off behaviour is identical to today; the own observability events and the RF-14 evals sync are not changed |
| RF-17 | Conversational semantic memory (optional) | Lets the agent recall useful facts a customer stated in earlier conversations, across sessions, without mixing them with bank policy or official data: facts are extracted from the manager's messages (never the full transcript), stored per `customer_id` with exact value, type, source (`customer-stated`), capture date and status/validity, consolidated with corrections and contradictions (a newer statement supersedes, a conflict is flagged, stale ones expire), retrieved only for the right customer and only when relevant to the current request, and sent to the LLM as untrusted, labelled context (origin and date shown) that never overrides the current MCP values or the RAG policies; it stays logically separate from the fixed documentary RAG collection, respects the context budget and guardrails, supports deletion and a stated retention, and a memory failure never stops the normal MCP, RAG and LLM flow. The smallest sufficient storage is chosen in the spec (a structured table first, embeddings only if justified), with an ADR |

Each RF is deliverable on its own and has its own spec/plan (Phase 3).

## 5. Dependencies and waves

| Wave | Features | Depends on |
|---|---|---|
| 0 | RF-01 | — |
| 1 (parallel) | RF-02, RF-03, RF-04, RF-05, RF-06 | RF-01 (RF-03 and RF-04 build on the Go skeleton of RF-02: merge RF-02 first) |
| 2 (parallel) | RF-07, RF-08 | RF-07: 02, 05, 06 · RF-08: 03, 04, 05 |
| 3 | RF-09 | 07, 08 |
| 4 (parallel) | RF-11, RF-12 | RF-11: 09 · RF-12: 06, 07 |
| 5 (optional) | RF-10 | 05 (events), 07 (LLM call) |
| 5 | RF-13 | 11 (the screen it restyles; parallel with RF-10, they share no files) |
| 5 (optional) | RF-14 | 10 (Langfuse adapter), 12 (evals); parallel with RF-13, they share no files |
| 6 | RF-15 | 13 (the screen it corrects); parallel with RF-14, they share no files |
| 6 (optional) | RF-16 | 10 (Langfuse adapter and trace context), 09 (the agent turn it traces); parallel with RF-15, they share no files |
| 6 (optional) | RF-17 | 05, 06, 07 (session state, context worker, RAG it builds on; the exact ones are confirmed in the spec); parallel with RF-15 and RF-16, the spec checks the shared files |

Demo scenarios (§7) are verified end to end in RF-09; each earlier RF covers its part with deterministic tests.

## 6. Out of scope (YAGNI)

Hybrid search, reranking, `search_knowledge` in Go, Redis, LLM Question Phraser, independent agents, microservices, async processing, cloud services, fine-tuning, real authentication, contracting/approval/money movement, real data, dashboards and alert rules, and (for RF-13) a dark theme, logos or brand assets, new screens, animations beyond the loading skeleton and spinner, and any API change; and (for RF-14) writing anything back from Langfuse into the repo, a hosted dataset as source of truth, and making CI depend on the network or on Langfuse credentials.

## 7. Demo success criteria

Each scenario works end to end:

1. **Happy path**: conversation gives objective and monthly capacity → READY → scenarios A and B with capacity compatibility flagged.
2. **Missing capacity** → NOT_READY → topic "Capacidade mensal" with its natural question.
3. **Income conflict** (conversation × MCP) → blocking conflict → clarification topic.
4. **Stale balance** → REFRESH_SYSTEM preserved → next run re-queries.
5. **Unsupported journey** → UNSUPPORTED → human referral.
6. **Malicious RAG document** → treated as data; flow does not obey.
7. **Manager without link** → 403 before any retrieval.

Also: UI shows "valores fictícios, não são ofertas"; facts and hypotheses are visually distinct everywhere; the manager can correct and decide (the AI does not decide); the demo fits 10 minutes; `docker compose up` works with only the user's LLM key; the screen follows the Manager Workspace design system (RF-13): orange only fills and graphite writes, WCAG AA contrast, desktop 1440 and tablet 1024 layouts, every state shown with icon and text, and no external font or asset request from the browser.

## 8. Open questions

See [DECISIONS-PENDING.md](DECISIONS-PENDING.md).
