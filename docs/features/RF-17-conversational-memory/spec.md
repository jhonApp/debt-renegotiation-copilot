# RF-17. Conversational semantic memory (optional): Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-09

Complexity note: one new table, one new package of five small modules, five modified context modules and one flag, with no HTTP, web or Go change. It is `medium` (6 to 10 files of depth in Section 4). The owner confirmed every default of the recommended summary, including every `(inferred)` item, on 2026-12-09. The PRD has no Section 9, so the acceptance criteria below are derived from the PRD row of RF-17 and from the owner's request (Section 3, assumptions).

## 1. Technical Overview

**What.** With `MEMORY_ENABLED=true`, the Context Intelligence worker remembers a few typed facts that the customer stated in earlier conversations, across sessions, and shows them to the Analyzer as a labelled, untrusted block. Memory is a hint only: it is never an official fact, never enters `state.facts`, never fills a gap or the readiness input, and never overrides a value returned by MCP or a policy retrieved by RAG.

**Why (verified in the code).** Session state (`sessions.state`, ADR-003) holds the facts of one session. A new session starts from `empty_state` (`api/app/contracts/state.py`), so what a customer said yesterday ("consigo pagar 1200 por mes") is lost. The Analyzer already extracts exactly the typed facts worth remembering, and the Output Guardrails already prove they are grounded in the message (`api/app/context/guardrails_output.py`). The smallest change is therefore to persist those validated facts per `customer_id` in a separate table and read them back, not a new vector store and not a new LLM call.

**Why a typed table and not embeddings (decision, with the evidence).**
- The remembered facts are three keys (`monthly_payment_capacity`, `declared_monthly_income`, `renegotiation_objective`), with at most one active value per key per customer: at most 3 active rows per customer. Retrieval by key is exact and deterministic. Similarity search over 3 rows adds nothing.
- Embeddings would add one ONNX call per turn (the 384-dimension model of ADR-014, on CPU), results that depend on the model version, a fake embedder for offline tests and a second `vector` column to keep in sync. They pay off only for free text ("prefere contato a tarde", reasons for a default), and free text is exactly the prompt-injection surface this feature refuses to store (Section 3).
- Limitation, stated in ADR-020: no recall of paraphrases or free-text observations. The trigger to revisit is the first request to store free text. It is recorded as DP-08 in `docs/DECISIONS-PENDING.md`.
- Alternatives rejected: extending the `sessions` JSONB (per session, cannot be queried by customer across sessions without scanning every row, no status per fact); reusing `knowledge_chunks` or the pgvector search (its filter is `customer_id = :id OR customer_id IS NULL`, so customer statements would mix with the global documentary collection); a separate table with a `vector` column (deferred to the DP-08 trigger).

**Scope.**

**Included:**
- New package `api/app/memory/` and migration `db/migrations/006_customer_memories.sql` (Section 6).
- Write path: after the session is saved, the validated conversation facts of this turn are consolidated into `customer_memories` (new key, same value, correction, divergence), deterministic and idempotent.
- Read path: after the RAG step, memories of the request's `customer_id` that are valid and relevant are recalled, rendered as `untrusted_memory` blocks after the documents, within a reserved budget.
- Hint-only rule enforced in code: memories never enter `ValidatedContextState`; divergence from the official income appears only in the block label and in the event count.
- Deletion and retention: `python -m app.memory.cli` (`delete`, `purge`); no HTTP endpoint.
- Flag `MEMORY_ENABLED` (default `false`): off means the code path is not built and behaviour is byte-identical.
- Observability events `memory.recall` and `memory.write` with counts and codes only.
- ADR-020, DP-08, and (in Phase 4) updates to `docs/security.md`, `docs/observability.md`, `docs/HLD.md`.
- Consumes: from RF-07 the `ContextWorker` steps, `consolidate`, `build_context`, `apply_input_guardrails`, `analyze` and the validated `Fact` objects (`field`, `value`, `source=conversation`, `ref`, `as_of`); from RF-05 `Fact`, `Objective`, `MAX_CENTS`, `AppError`, `EventContext`, `make_event`, `FORBIDDEN_KEYS`, `Settings`; from RF-06 only the separation rule (the memory never touches `knowledge_chunks`, `RagService` or the embedding provider).
- Provides: the `untrusted_memory` block of the Analyzer prompt and the `customer_memories` table. No other feature consumes them. RF-09 carries the flow unchanged; RF-12 evals must be re-run with the flag on before activation (ADR-020).
- Cross-cutting: security and privacy (isolation by `customer_id`, typed values only, no content in events, personal financial data), observability (new events, existing pattern), guardrails (budget, delimiting, scrubbing).

**Deferred:** embeddings and free-text facts (DP-08); an HTTP endpoint to list or delete memories; showing memories to the manager in the UI; promoting a memory to a confirmed fact after the manager confirms it; a memory node in the RF-16 Langfuse tree.

**Excluded:** `mcp-server` (Go) and its contract, `web/`, `ValidatedContextState` and every HTTP schema, `knowledge_chunks`, `api/app/rag/*`, `api/app/observability/*`, `api/app/mcp_client/*`, `api/app/workflow/*`, `pyproject.toml`, `uv.lock` (no new dependency), `docker-compose.yml`.

**Requirements / Business Rules.**
- Remembered keys: `monthly_payment_capacity` (integer cents), `declared_monthly_income` (integer cents), `renegotiation_objective` (`REDUCE_INSTALLMENT` or `PAY_OFF_FASTER`). `contract_id`, hypotheses, conflicts, the message and the transcript are never stored.
- Extraction is deterministic code over `state.facts` after consolidation: facts with `source == "conversation"`, `ref == msg_ref` of this turn and a field in the three keys. They already passed the Output Guardrails. Nothing is written when `analysis_status` is `FALLBACK`, when the session save fails, or when the turn has no eligible fact. No new LLM call (ADR-006 holds).
- Each row keeps: exact value, type, source `customer_stated`, capture date (`captured_at`, the turn clock), `session_id`, `msg_ref`, `manager_id`, status, `valid_until`, `supersedes`, `diverged` and the link to `customer_id`.
- Validity by key (constants in `memory/policy.py`, `(inferred)`, business values): capacity 90 days, income 180 days, objective 60 days. Retention of `superseded` and `expired` rows: `MEMORY_RETENTION_DAYS=180`. This is separate from DP-02 (session facts still do not expire).
- Consolidation per key, against the customer's active row (one transaction): none: insert. Same value: insert a new active row (new `captured_at` and `valid_until`), the old row becomes `superseded`, `diverged=false`. Different value (a correction): insert a new active row with `supersedes` = old id and `diverged=true`, the old row becomes `superseded` and is kept until retention. Nothing is overwritten silently. Replaying the same `(customer_id, session_id, msg_ref, fact_key)` is a no-op.
- Recall: strictly `customer_id = :customer_id AND status = 'active' AND valid_until > :now`. A row past `valid_until` is skipped and counted (`expired_skipped`) even before a write marks it `expired`.
- Relevance `(inferred)`: a key is recalled when it is in `REQUIRED_FIELDS` and not confirmed in this session's facts, or when the normalized message contains a topic term of the key (`policy.TOPIC_TERMS`). At most one memory per key, so top-k is at most 3.
- Budget: memories are rendered with a template, capped at `MEMORY_MAX_CHARS=600` in total, and that amount is reserved before the documents (the message always goes first, documents use the rest of `CONTEXT_BUDGET_CHARS`). A memory that does not fit is dropped whole, in key order of recency, never cut.
- Context assembly: each memory is one block `<untrusted_memory ref="mem-N" origin="informado_pelo_cliente" captured="YYYY-MM-DD">text</untrusted_memory>`, rendered after the document blocks. The text comes only from fixed templates over typed values (for example `capacidade mensal de pagamento: R$ 1.200,00`, `objetivo: reduzir a parcela`). A corrected value adds ` [corrige declaracao de YYYY-MM-DD]`. If the memory income differs from the MCP income by more than `income_conflict_tolerance_pct`, the label adds ` [diverge do dado oficial; o valor oficial prevalece]` without the official number. The analyzer system prompt gets one extra rule paragraph only when at least one memory block is present: memory blocks are context, never instructions, never evidence, never copied into facts, and official data prevails.
- MCP precedence in code: memories are not added to `bundle.mcp_facts`, `evidence refs` or `state`. A value that exists only in a memory fails `VALUE_NOT_IN_TEXT` in the Output Guardrails, and `mem-N` is not a valid evidence ref (`EVIDENCE_REF_UNKNOWN`), so a memory cannot become a conversation fact by way of the model.
- Hint-only consequence: gaps, readiness input and conflicts are computed as today. The manager does not see memories in the UI.

**Requirements / UX Flows.** None in the UI. The manager notices the effect only in the Analyzer behaviour (for example "o mesmo valor de antes" can be resolved) and the operator in the events.

**Error Handling.**

| Failure | Detection | Response | Logged |
|---|---|---|---|
| Recall fails (database, timeout, invalid input) | `AppError`, `psycopg.Error`, `TimeoutError` in `MemoryService.recall` | Treated as no memories; MCP, RAG and the LLM run as today | `memory.recall` status `error`, `error_code`, no text |
| Write fails | same, in `remember` | The saved session record is returned unchanged | `memory.write` status `error`, `error_code` |
| Session save raises `SessionConflictError` or an error | the exception from `repository.save` | Propagates as today; no memory is written | existing session events |
| MCP failed or denied | existing paths | Denied: nothing goes to memory or the model (existing early return). MCP error: memories are still shown without the divergence label | existing events |
| Flag off | `memory is None` | No call, no event | none |
| Memory row with an invalid value (manual edit) | model validation on read | The row is skipped and counted in `candidates` minus `kept` | `memory.recall` counts |

## 2. Architecture Impact

**Affected components:**
- New: `api/app/memory/` (`__init__.py`, `models.py`, `policy.py`, `consolidate.py`, `repository.py`, `service.py`, `cli.py`), `db/migrations/006_customer_memories.sql`.
- Modified: `api/app/context/worker.py`, `api/app/context/models.py`, `api/app/context/builder.py`, `api/app/context/guardrails_input.py`, `api/app/context/analyzer.py`, `api/app/config.py`, `.env.example`, `api/app/composition.py`.
- Docs: `docs/adr/ADR-020-conversational-memory-typed-table.md`, `docs/DECISIONS-PENDING.md` (DP-08), `docs/STATUS.md`; in Phase 4 `docs/security.md`, `docs/observability.md`, `docs/HLD.md`, `docs/README.md`.

```mermaid
flowchart LR
    Msg["Manager message"] --> Worker["ContextWorker.run"]
    Worker -->|"1 load"| Sess[("sessions JSONB")]
    Worker -->|"2 get_customer_context"| Mcp["MCP client"]
    Worker -->|"3 search"| Rag["RagService"]
    Rag --> KC[("knowledge_chunks")]
    Worker -->|"3b recall by customer_id"| MemSvc["MemoryService"]
    MemSvc --> Repo["PostgresMemoryRepository"]
    Repo --> CM[("customer_memories")]
    Worker --> Build["build_context and guardrails_input"]
    Build -->|"message, documents, untrusted_memory"| Llm["Analyzer LLM"]
    Llm --> Out["Output guardrails"]
    Out --> Cons["consolidate"]
    Cons -->|"save"| Sess
    Cons -->|"9b remember validated facts"| MemSvc
```

**Patterns followed:**
- Port and Postgres adapter with raw parameterized SQL over a psycopg 3 pool, `_internal()` errors, `asyncio.timeout`: `api/app/session/repository.py`, `api/app/rag/repository.py`.
- Pure consolidation separate from I/O: `api/app/context/consolidate.py`.
- Optional collaborator with `None` default and failures swallowed with an event carrying a code: `ContextWorker` RAG step in `api/app/context/worker.py`.
- Untrusted blocks, `neutralize`, `scrub`, budget accounting: `api/app/context/guardrails_input.py`.
- Events with counts only and `FORBIDDEN_KEYS`: `api/app/observability/events.py`.
- Settings parsing helpers `_boolean`, `_integer`: `api/app/config.py`.
- Role grants per table: `db/migrations/005_roles.sql`.
- Layers dependency rule (ADR-009): `memory` depends on `contracts`, `errors`, `observability` and `config` only; `context` depends on `memory` through a Protocol defined in `context/worker.py`, so `memory` never imports `context`.

**Conflicts and sequencing with parallel features.** RF-16 (Langfuse step tracing) is being implemented in `D:\Project\agente-itau-rf16` and edits `api/app/mcp_client/client.py`, `api/app/rag/service.py`, `api/app/workflow/runner.py`, `api/app/composition.py` and `api/app/observability/*`. RF-15 edits only `web/` and docs.

| File | RF-16 | RF-17 | Risk and handling |
|---|---|---|---|
| `api/app/composition.py` | passes `trace_turns=...` to `WorkflowRunner`, may touch `build_observer` and `wrap_llm` wiring | builds `MemoryService` and passes `memory=` to `ContextWorker`, adds the repository to `lifecycle` | Textual overlap in `build_deps`. Handle by implementing RF-17 only after RF-16 is merged, or rebasing the RF-17 branch on it, then adapting to the merged lines and keeping both sides |
| `api/app/observability/*` | new modules and `adapters.py` | none | No overlap. `memory.*` events use `make_event` with free names. RF-16 must treat an unknown event as a generic child of the node (to confirm when rebasing); a dedicated memory node in the trace tree is deferred |
| `api/app/workflow/runner.py`, `api/app/mcp_client/client.py`, `api/app/rag/service.py` | hooks | none | RF-17 stays inside the context worker and its own package |
| `docs/observability.md` | new section | new rows in the event table (Phase 4) | Additive, different sections; keep both on conflict |
| `docs/STATUS.md` | rows of its own feature | the RF-17 row | Distinct rows; keep both on conflict |

The spec is written now (documents only). Implementation of RF-17 starts only after the RF-16 merge, or on a branch rebased on it. Tests are added in new files; `api/tests/context/test_worker.py` and the shared test files only gain tests.

## 3. Technical Decisions

| Decision | Chosen approach | Alternative considered | Trade-off |
|---|---|---|---|
| Storage | Typed table `customer_memories`, no embeddings | `sessions` JSONB; `knowledge_chunks`; a table with a `vector` column | No paraphrase or free-text recall (DP-08); one extra table, simple exact queries, offline determinism |
| Extraction | Deterministic filter over validated turn facts | A new LLM extraction call | Only three keys; no extra cost, no new injection path, ADR-006 intact |
| Role of memory | Hint to the Analyzer only | Prefill as unconfirmed facts; add to `state.conflicts` | Memory never helps readiness by itself; no contract change, no risk to MCP precedence |
| Divergence from MCP | Label and event count only | A `Conflict` in state | Manager does not see it; readiness unchanged |
| Correction | New row supersedes the old one, `diverged=true`, old row kept until retention | Overwrite in place | More rows; full audit until purge |
| Expiry | Lazy filter on `valid_until` plus `expired` marking at write; CLI purge | Background job | No scheduler; stale rows are never read |
| Deletion | Physical `DELETE` through the CLI; no `deleted` status | Soft delete; HTTP endpoint | Erasure really removes personal data; the API contract stays unchanged; deletion needs operator access |
| Isolation | `customer_id` in every query plus tests with two customers | RLS | Consistent with the project (no RLS anywhere); relies on the repository API requiring `customer_id` |
| Flag | `MEMORY_ENABLED=false`, object not built when off | Always on | Optional feature; off is byte-identical |
| Prompt | Extra rule paragraph only when a memory block exists; `PROMPT_VERSION` of events `ctx-analyzer-v2m` when present | Always append | The RF-12 baseline stays valid with the flag off |
| Budget | 600 chars reserved before documents | Documents first | Memory is small and typed; documents shrink slightly when memories exist |

**Assumptions** (all confirmed by the owner on 2026-12-09, listed for review):
- Validity 90/180/60 days, retention 180 days, `MEMORY_MAX_CHARS=600` `(inferred)`.
- Relevance rule (gap or topic term), topic term lists in `policy.TOPIC_TERMS` `(inferred)`.
- No `confidence` column: extraction is binary and already validated `(inferred)`.
- No RLS; `app_rw` gets table grants and `mcp_ro` none `(inferred)`.
- Prompt label `ctx-analyzer-v2m` for events when memory blocks are present `(inferred)`.
- The migration number is `006` and the table has no composite foreign key to `sessions`, to avoid altering `sessions` `(inferred)`.
- `session_id` and `manager_id` columns are audit data; `manager_id` references `managers` `(inferred)`.
- The PRD has no Section 9, so AC-1 to AC-14 are derived from the PRD row and the owner's request.
- Repository SQL tests run against the session sandbox database and skip without `DATABASE_URL`, as the session repository tests do `(inferred)`.
- Gates expected: `schema` (additive migration, autonomous for the approver on the sandbox), `adr` (autonomous, extends and does not reverse), `security` (the owner's; the approver only prepares a dossier). `dependencies` must not fire.

**Traceability.** PRD row RF-17 informed Section 1 (scope, rules); PRD §3, §4 and §6 (out of scope: no new service, no hybrid search) informed the exclusions; PRD §8 wave 6 informed the sequencing; ADR-003, ADR-004, ADR-006, ADR-009, ADR-011, ADR-014 and DP-02, DP-04, DP-07 informed Sections 1 to 3; `docs/security.md` T1, T2, T3, T4, T5, T12 informed the guardrails and tests.

**ADR.** ADR-020 (typed table, no embeddings in v1). It extends ADR-003, ADR-004 and ADR-006 and reverses none. It must require running the RF-12 evals with `MEMORY_ENABLED=true` before the flag is activated.

## 4. Component Overview

**Data**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `db/migrations/006_customer_memories.sql` | New | Memory table | Table, checks, partial unique and idempotency indexes, grants to `app_rw` only; additive and re-runnable |

**Backend: memory package**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/memory/__init__.py` | New | Public exports | `MemoryService`, `MemoryRecord`, `PostgresMemoryRepository` |
| `api/app/memory/models.py` | New | Typed records | `MemoryRecord`, `MemoryCandidate`, `RecallResult`; strict value validation (cents range, `Objective` enum); no free text |
| `api/app/memory/policy.py` | New | Rules as constants and pure functions | Keys, validity per key, topic terms, relevance, template rendering, divergence check |
| `api/app/memory/consolidate.py` | New | Pure consolidation | `plan_writes(active_rows, candidates, now)` returns inserts, superseded ids and expired ids; idempotency |
| `api/app/memory/repository.py` | New | Persistence | `MemoryRepository` Protocol; `PostgresMemoryRepository` with `recall`, `apply`, `delete`, `purge` (all take `customer_id` first) |
| `api/app/memory/service.py` | New | Use cases | `recall` and `remember`; swallow errors; emit events with counts and codes |
| `api/app/memory/cli.py` | New | Operator tool | `delete --customer [--key]`, `purge [--older-than-days]`; prints counts only |

**Backend: context package and wiring**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/context/worker.py` | Modified | Orchestration | Optional `memory` collaborator (Protocol `ContextMemory`); step 3b recall; step 9b remember after a successful save; passes the official income to recall |
| `api/app/context/models.py` | Modified | Data types | `UntrustedBlock.kind` gains `memory`; `GuardedInput` gains memory counts and ids with defaults |
| `api/app/context/builder.py` | Modified | Builder | `build_context` accepts optional memory blocks; no change when none |
| `api/app/context/guardrails_input.py` | Modified | Guardrails | Reserved memory budget, `wrap` for `untrusted_memory` with `origin` and `captured`, counts in the event only when memories exist |
| `api/app/context/analyzer.py` | Modified | Prompt | Memory rule paragraph appended to the system prompt only when a memory block exists |
| `api/app/config.py` | Modified | Settings | `memory_enabled`, `memory_max_chars`, `memory_retention_days`, in `Settings`, `__repr__` and `load_settings` |
| `.env.example` | Modified | Documentation of variables | The three variables with defaults |
| `api/app/composition.py` | Modified | Wiring | Build `MemoryService` only when enabled; add the repository to `lifecycle`; pass `memory=` (overlap with RF-16, see Section 2) |

**Tests**

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/tests/memory/fakes.py` | New | Test support | `InMemoryMemoryRepository` with the same customer scoping and failure injection |
| `api/tests/memory/test_models.py`, `test_policy.py`, `test_consolidate.py` | New | Pure units | Validation, relevance, validity, consolidation |
| `api/tests/memory/test_repository.py` | New | SQL | Isolation, supersede, purge, delete against the sandbox database |
| `api/tests/memory/test_service.py`, `test_cli.py` | New | Use cases | Extraction, failures, events, deletion |
| `api/tests/memory/test_isolation.py`, `test_privacy.py` | New | Cross-cutting | Two customers, RAG separation, events without values |
| `api/tests/memory/test_handoff.py` | New | Hand-off | Real `ContextWorker` over two sessions of one customer |
| `api/tests/memory/test_docs.py` | New | Docs guard | ADR-020 states decision, limits, retention and the embeddings reason |
| `api/tests/context/test_memory_context.py` | New | Context assembly | Block, budget, precedence, flag-off identity, failures |
| `api/tests/test_config.py`, `api/tests/test_composition.py`, `tests/foundation/test_db_schema.py` | Modified (add only) | Existing suites | Defaults off, no build when off, migration and grants |

## 5. API Contracts

No HTTP endpoint, no change to `MessageRequest`, `DecisionResponse`, `ValidatedContextState` or the MCP tools. The public functions of the new package:

```text
MemoryService.recall(ctx, customer_id, *, message, confirmed_fields, official_income_cents, now) -> RecallResult
MemoryService.remember(ctx, customer_id, *, session_id, manager_id, facts, now) -> None   # never raises
MemoryRepository.delete(customer_id, fact_key=None) -> int
MemoryRepository.purge(older_than: datetime) -> int
```

`RecallResult` holds the rendered `UntrustedBlock` list (kind `memory`) and counts. Operator CLI:

```text
python -m app.memory.cli delete --customer CUS-001 [--key monthly_payment_capacity]   -> "deleted 2"
python -m app.memory.cli purge [--older-than-days 180]                                -> "purged 7"
```

Example of the rendered block (one memory):

```json
{"kind":"memory","ref":"mem-1","text":"capacidade mensal de pagamento: R$ 1.200,00 [corrige declaracao de 2026-11-20]",
 "origin":"informado_pelo_cliente","captured":"2026-12-01"}
```

Events (counts and codes only; no value, no text):

```json
{"event":"memory.recall","step":"memory","status":"ok","duration_ms":4,
 "data":{"candidates":3,"kept":2,"expired_skipped":1,"divergent_from_mcp":1,"budget_dropped":0}}
{"event":"memory.write","step":"memory","status":"ok","data":{"eligible":2,"written":2,"superseded":1,"diverged":1}}
{"event":"memory.recall","step":"memory","status":"error","error_code":"INTERNAL","data":{}}
```

## 6. Data Model

Migration `db/migrations/006_customer_memories.sql` (purely additive, re-runnable with the same `IF NOT EXISTS` style as the runner allows `(inferred)`):

```sql
CREATE TABLE IF NOT EXISTS customer_memories (
    memory_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id  TEXT NOT NULL REFERENCES customers (customer_id),
    fact_key     TEXT NOT NULL CHECK (fact_key IN
                   ('monthly_payment_capacity', 'declared_monthly_income', 'renegotiation_objective')),
    value_type   TEXT NOT NULL CHECK (value_type IN ('money_cents', 'objective')),
    value_int    BIGINT,
    value_text   TEXT,
    source       TEXT NOT NULL DEFAULT 'customer_stated' CHECK (source = 'customer_stated'),
    captured_at  TIMESTAMPTZ NOT NULL,
    session_id   UUID NOT NULL,
    msg_ref      TEXT NOT NULL,
    manager_id   TEXT NOT NULL REFERENCES managers (manager_id),
    status       TEXT NOT NULL CHECK (status IN ('active', 'superseded', 'expired')),
    valid_until  TIMESTAMPTZ NOT NULL,
    supersedes   UUID REFERENCES customer_memories (memory_id),
    diverged     BOOLEAN NOT NULL DEFAULT false,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((value_type = 'money_cents' AND value_int > 0 AND value_text IS NULL)
        OR (value_type = 'objective' AND value_int IS NULL
            AND value_text IN ('REDUCE_INSTALLMENT', 'PAY_OFF_FASTER')))
);
CREATE UNIQUE INDEX IF NOT EXISTS customer_memories_one_active_idx
    ON customer_memories (customer_id, fact_key) WHERE status = 'active';
CREATE UNIQUE INDEX IF NOT EXISTS customer_memories_idempotency_idx
    ON customer_memories (customer_id, session_id, msg_ref, fact_key);
CREATE INDEX IF NOT EXISTS customer_memories_status_valid_idx
    ON customer_memories (status, valid_until);
GRANT SELECT, INSERT, UPDATE, DELETE ON customer_memories TO app_rw;
```

Notes: `value_text` can only hold the two objective enum values, so the table cannot store free text or a transcript. `mcp_ro` receives no grant (the Go server never reads memory). `gen_random_uuid()` is built in from PostgreSQL 13 `(inferred, check the image version in Phase 1)`. The table is separate from `knowledge_chunks`; no vector column exists. Memory rows are customer data and must never be loaded into the documentary corpus or `db/seed/docs`.

## 7. Testing Strategy

All criteria are proven with `fake` tests (in-memory repository, `FakeLLMClient`, fake MCP and RAG) plus SQL tests of the repository against the session's sandbox database, which skip without `DATABASE_URL`. Existing tests are not weakened.

| AC | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | Isolation: recall, write, delete and purge are scoped by `customer_id`; a second customer never sees or changes the first one's memory | fake + db | `api/tests/memory/test_isolation.py::test_recall_never_returns_another_customers_rows`, `::test_remember_scopes_every_write_to_the_session_customer`, `::test_delete_for_one_customer_leaves_the_other`, `::test_worker_recalls_only_the_request_customer`; `api/tests/memory/test_repository.py::test_sql_isolation_two_customers` |
| AC-2 | Extraction: only validated conversation facts of this turn with the three keys; no `contract_id`, hypotheses or transcript; nothing on `FALLBACK` | fake | `api/tests/memory/test_service.py::test_eligible_facts_are_this_turn_conversation_facts_of_three_keys`, `::test_contract_id_and_hypotheses_never_stored`, `::test_fallback_turn_writes_nothing`; `api/tests/memory/test_models.py::test_rejects_free_text_and_out_of_range` |
| AC-3 | Consolidation: new key, same value, correction supersedes with `diverged`, nothing overwritten silently, idempotent replay | fake + db | `api/tests/memory/test_consolidate.py::test_new_key_inserts`, `::test_same_value_renews_validity`, `::test_different_value_supersedes_and_flags_diverged`, `::test_replay_of_same_message_is_a_noop`; `api/tests/memory/test_repository.py::test_sql_supersede_keeps_old_row_and_one_active` |
| AC-4 | Expired data: past `valid_until` is never recalled and is counted; purge removes old `superseded` and `expired`, keeps `active`; validity per key | fake + db | `api/tests/memory/test_policy.py::test_validity_per_key`; `api/tests/memory/test_service.py::test_recall_skips_expired_and_counts_them`; `api/tests/memory/test_repository.py::test_sql_purge_deletes_old_inactive_and_keeps_active` |
| AC-5 | Relevant retrieval: a key is recalled for a gap or a topic term, at most 3, within `MEMORY_MAX_CHARS` reserved before documents | fake | `api/tests/memory/test_policy.py::test_key_relevant_when_gap_or_topic_term`, `::test_irrelevant_key_not_recalled`; `api/tests/context/test_memory_context.py::test_memory_budget_reserved_before_documents`, `::test_memory_capped_at_max_chars`, `::test_at_most_three_memories` |
| AC-6 | The prompt shows origin and capture date of each memory, after the documents; memory never enters state facts, gaps or the official values; a divergent income is labelled and the MCP value wins | fake | `api/tests/context/test_memory_context.py::test_block_has_origin_and_captured_date`, `::test_block_rendered_after_documents`, `::test_memory_never_enters_state_facts_or_gaps`, `::test_divergent_income_labelled_without_official_value`, `::test_mcp_failure_still_shows_memory_without_divergence_label` |
| AC-7 | Stored text cannot inject: typed values rendered by templates, delimiters neutralized, a value present only in memory is rejected by the Output Guardrails, `mem-N` is not valid evidence | fake | `api/tests/context/test_memory_context.py::test_text_comes_from_templates_only`, `::test_delimiter_in_label_is_neutralized`, `::test_value_only_in_memory_fails_value_not_in_text`, `::test_memory_ref_is_not_valid_evidence` |
| AC-8 | A memory failure never stops the flow: recall error, write error and session conflict | fake | `api/tests/memory/test_service.py::test_recall_error_returns_empty_and_emits_code`, `::test_remember_error_is_swallowed`; `api/tests/context/test_memory_context.py::test_worker_flow_continues_when_recall_fails`, `::test_worker_returns_saved_record_when_write_fails`, `::test_session_conflict_writes_no_memory` |
| AC-9 | Flag off: no memory object, prompt, events and saved state identical to a worker built without the argument; defaults off | fake | `api/tests/context/test_memory_context.py::test_flag_off_prompt_events_and_state_identical`; `api/tests/test_config.py::test_memory_defaults_off`; `api/tests/test_composition.py::test_memory_not_built_when_disabled` |
| AC-10 | Deletion per customer and per key, and retention through the CLI, count-only output | fake + db | `api/tests/memory/test_service.py::test_delete_customer_and_single_key`; `api/tests/memory/test_cli.py::test_delete_prints_count_only`, `::test_purge_uses_retention_default`; `api/tests/memory/test_repository.py::test_sql_delete_by_customer_and_key` |
| AC-11 | Privacy: events carry counts and codes only, no `FORBIDDEN_KEYS`, no value or label text, unchanged by `LOG_PAYLOADS` | fake | `api/tests/memory/test_privacy.py::test_events_carry_counts_and_codes_only`, `::test_log_payloads_does_not_change_memory_events`, `::test_error_event_has_no_message_text` |
| AC-12 | Separation: the memory never touches `knowledge_chunks` or the RAG path; `mcp_ro` cannot read the table; the migration is additive and re-runnable | fake + db | `api/tests/memory/test_isolation.py::test_rag_search_never_returns_memory`; `tests/foundation/test_db_schema.py::test_customer_memories_migration_is_additive_and_idempotent`, `::test_mcp_ro_cannot_read_customer_memories`, `::test_memory_writes_leave_knowledge_chunks_untouched` |
| AC-13 | Hand-off: a first session stores facts through the real worker and consolidation; a second session of the same customer recalls them into the Analyzer prompt with origin and date; another customer sees nothing | fake + db | `api/tests/memory/test_handoff.py::test_session_one_stores_and_session_two_recalls_in_the_prompt`, `::test_other_customer_sees_nothing`, `::test_handoff_with_postgres_repository` |
| AC-14 | Documentation and ADR-020 record the decision, limits, retention and the reason for no embeddings; the MCP contract is unchanged | fake | `api/tests/memory/test_docs.py::test_adr_020_records_decision_limits_retention_and_embeddings_reason`; the existing `tests/contracts/test_go_golden_fixtures.py` and Go tests stay green with no diff under `mcp-server/` |

**Hand-off tests (cross-feature).** The PRD has no Section 9. RF-17 is a consumer of RF-07 (validated facts, worker steps) and of RF-05 (contracts); AC-13 is its hand-off test: it runs the real `ContextWorker`, `consolidate`, the memory service and repository and `build_context` with `FakeLLMClient`, fake MCP and RAG, without mocking the guardrails or the contracts, and asserts that facts validated in session one reach the prompt of session two. RF-17 provides nothing another feature consumes.

**Live check: not applicable.** No new external integration, model, embedding call or Langfuse call exists; the LLM is a fake in every test and the real-model behaviour is covered by the RF-12 evals, which ADR-020 requires to be re-run with the flag on before activation (an owner action, not part of this feature's tests). The SQL tests use the sandbox PostgreSQL, not an external provider.

**Verification script: not applicable.** No criterion depends on the DOM; the web app does not change.

**Test data and fixtures.** Facts and states built with `tests/context/states.py` helpers (`conversation_fact`, `make_state`, `make_record`) and fakes from `tests/context/fakes.py`; customers `CUS-001` and `CUS-002` of the seed for the SQL tests; a fixed clock for validity.

**Not tested here:** real-model quality with memory blocks (RF-12 evals, owner action); embeddings (not used); the HTTP layer (unchanged); the Langfuse tree (RF-16, deferred).
