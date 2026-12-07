# RF-06. RAG: Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: medium · Status: Draft · Date: 2026-12-07

## 1. Technical Overview

**What.** The simplified RAG of ADR-004, in Python: an `EmbeddingProvider` port with a local multilingual implementation, a manual `ingest.py` that loads the fixed corpus (`db/seed/docs/*.md`) into `knowledge_chunks`, and a `RagService` that returns the top-3 chunks by vector similarity for a customer (own documents plus institutional ones). It contains no workflow, no LLM and no HTTP route.

**Why.** Context Intelligence (RF-07) needs past-attendance history and institutional policies as context, and the evals (RF-12) need to measure Recall@K and Precision@K. RAG is never the source of balance, rate, eligibility or financial rule (ADR-004, HLD); retrieved text is untrusted data (docs/security.md T1), and access is always scoped to the customer (T3).

**Scope.**

**Included:**
- `EmbeddingProvider` port (`dimension`, `embed(texts)`), a local ONNX implementation through `fastembed` with the multilingual model `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions, the `vector(384)` of RF-01), and the dimension check that rejects any other size.
- Document parsing and chunking: front matter validation, paragraph chunking grouped up to 1200 characters, no overlap.
- `ingest.py` (`python -m app.rag.ingest`, `make ingest`): idempotent, per-document transaction, pruning of documents that left the corpus, summary event.
- `KnowledgeRepository` over PostgreSQL (`app_rw` role): replace a document's chunks, prune, and the filtered top-K cosine search.
- `RagService.search(customer_id, query)`: embeds the query, searches, returns typed chunks with a score, emits `rag.search`; an empty result is not an error.
- Configuration (`EMBEDDING_MODEL`, `EMBEDDING_CACHE_DIR`, `RAG_TOP_K`), the `rag-empty` metric, and a candidate ADR-014 recording the ONNX runtime choice.
- Consumes (input contracts): from RF-01 the table `knowledge_chunks`, the `app_rw` role and the 23 seed documents (one is a prompt-injection test document); from RF-05 `Settings`, `Observer`, `EventContext`, typed errors and `Frozen`. Provides (output contracts, consumers RF-07 for the service and its result model, RF-12 for the evals): the Python modules of Section 4.
- Cross-cutting: authorization (the search always takes a `customer_id` and filters on it; the caller, RF-09, has already authorized the manager) and observability (ADR-011: `rag.search` events without query text or content).

**Excluded:** the Input Guardrails, the delimiters that mark retrieved text as untrusted and the injection checks (RF-07), the Analyzer and `LLMClient` (RF-07), the evaluation dataset and the Recall@K and Precision@K metrics themselves (RF-12), hybrid search, reranking and query rewriting (DP-04, ADR-004), a different embedding model (DP-07), any Go change, any migration, `/debug/*` routes (RF-09), any LLM call.

**Requirements / Business Rules.**
- Search is pure vector search: cosine distance, top-K (default 3, `RAG_TOP_K` 1 to 10), filter `customer_id = :id OR customer_id IS NULL`. There is no search without a `customer_id`.
- The score is `1 - cosine_distance`. There is no score threshold: the three nearest chunks are returned even when they are weak matches (ADR-004). Fewer than K rows, or none, is a valid result.
- Retrieved text is returned unchanged, as data. The service never interprets it and never removes content; marking it untrusted is the job of RF-07. The malicious seed document is stored and retrieved like any other.
- Chunking: the front matter is removed; the body is split on blank lines into paragraphs; consecutive paragraphs are grouped while the group stays at or below 1200 characters; a single paragraph above the limit becomes its own chunk (no mid-sentence cut); the document title is prepended to the first chunk as `<title>\n\n`; no empty chunk is produced.
- Front matter (docs/seed): `doc_id`, `doc_type` in `attendance_history | policy | manual`, `customer_id` (an id or `null`), `title`. A missing field, an unknown `doc_type` or a repeated `doc_id` makes ingest fail with a `DocumentError` that names the file and the field, before anything is written.
- Ingest is idempotent: for each document it deletes the old chunks and inserts the new ones in one transaction, so a failure leaves the previous chunks of that document intact. After all documents, chunks of `doc_id`s that are no longer in the directory are deleted (pruning, disabled with `--no-prune`). Running it twice leaves the same rows.
- Every embedding must have exactly 384 dimensions (`EMBEDDING_DIM`, matching the migration). Another size raises `EmbeddingDimensionError` before any write or search.
- The embedding call is CPU-bound and runs in a worker thread (`asyncio.to_thread`) so it does not block the event loop. The model is loaded on first use, from `EMBEDDING_CACHE_DIR` when set.
- Events never carry the query text or any chunk content (the forbidden-key guard of RF-05 stays in force). `rag.search` records `top_k`, `scope` (`customer_and_institutional`), the returned `doc_ids`, the scores, `empty` and the duration. `rag.ingest` records document and chunk counts.

**Requirements / UX Flows.** No UI. Developer flow for later features: build an `EventContext` → `await rag.search(ctx, customer_id, query)` → receive a `SearchResult` with `chunks` and `empty`, or an `AppError`. Operator flow: `make ingest` after `make up` and `make seed` (the first run downloads the model, about 220 MB).

**Error Handling.**

| Case | Detection | Response | Logged |
|---|---|---|---|
| Invalid front matter | Parser | `DocumentError` (file and field named, no content), nothing written | `rag.ingest` status=error |
| Wrong embedding dimension | Length check on every vector | `EmbeddingDimensionError` (`INTERNAL` code family), no write or search | status=error |
| Model cannot load (no network, bad cache) | Exception from the provider | `AppError(INTERNAL)`, no cause in the message | status=error |
| Database failure or timeout | psycopg exception, `DB_TIMEOUT_S` | `AppError(INTERNAL)` | `rag.search` status=error |
| Empty query or customer id outside the id pattern | Pydantic or pattern check | `AppError(INVALID_ARGS)` before any embedding | status=error |
| No chunk matches (empty table or no visible document) | Zero rows | `SearchResult(chunks=[], empty=True)`, not an error | `rag.search` ok, `empty=true` |
| Forbidden key in an event | Observer guard (RF-05) | Key dropped, counted | `dropped_keys` |

## 2. Architecture Impact

**Affected components:** `api/app/rag/` (new package), `api/app/config.py` (modified: three settings), `api/app/observability/metrics.py` (modified: `rag_empty_rate`), `api/pyproject.toml` and `api/uv.lock` (modified: `fastembed`), `Makefile` (modified: `ingest`), `.env.example` (modified), `docs/adr/ADR-014-onnx-embeddings-fastembed.md` (new), new tests under `api/tests/rag/`.

```mermaid
flowchart LR
    Later["RF-07 Context Intelligence, RF-12 evals"] --> Svc["app.rag.RagService"]
    CLI["make ingest (python -m app.rag.ingest)"] --> Ingest["app.rag.ingest"]
    Ingest --> Parse["chunking: parse and chunk"]
    Ingest --> Prov["EmbeddingProvider"]
    Svc --> Prov
    Prov --> Onnx["FastEmbedProvider (local ONNX model)"]
    Ingest --> Repo["KnowledgeRepository"]
    Svc --> Repo
    Repo -->|"psycopg async, role app_rw"| DB[("PostgreSQL knowledge_chunks (pgvector)")]
    Corpus["db/seed/docs/*.md"] --> Ingest
    Svc --> Obs["Observer (rag.search events)"]
    Ingest --> Obs
    Obs --> Metrics["metrics: rag-empty rate"]
```

**Patterns followed.**
- Layer rule, ports as `Protocol`, Pydantic at boundaries, typed errors, `match/case` on enums: docs/adr/ADR-009, docs/guidelines.md (Python).
- Async psycopg with a pool, call timeout and `AppError(INTERNAL)` without cause: `api/app/session/repository.py` (RF-05).
- Frozen models and `Id` pattern: `api/app/contracts/common.py`. Events and the forbidden-key guard: `api/app/observability/` (RF-05).
- Table `knowledge_chunks` and its HNSW cosine index: `db/migrations/004_knowledge_chunks.sql`; grants of `app_rw` (SELECT, INSERT, UPDATE, DELETE): `db/migrations/005_roles.sql`.
- Corpus and its front matter: `db/seed/docs/*.md`, `tests/foundation/test_db_schema.py::test_corpus_files_front_matter`.
- Configuration style: `api/app/config.py` (validated at startup, names variables never values).

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Embedding runtime | `fastembed` (ONNX Runtime) with `paraphrase-multilingual-MiniLM-L12-v2`, behind `EmbeddingProvider` (owner) | `sentence-transformers` (needs torch) | Same model family and 384 dimensions as ADR-004 intends; no torch, so a small image and a fast `uv sync` in CI; refines ADR-004 (candidate ADR-014) |
| Chunking | Paragraphs grouped up to 1200 characters, no overlap (owner) | Fixed tokens with overlap | Documents are short (a few paragraphs); matches ADR-004 |
| Vector parameter | Pass the vector as text with a `::vector` cast (inferred) | `pgvector` Python package | No extra dependency; two queries only |
| Ingest atomicity | One transaction per document: delete then insert (owner) | Whole corpus in one transaction | A bad document leaves the others and its own previous chunks intact; simple |
| Pruning | Delete chunks of documents missing from the directory, off with `--no-prune` (owner) | Never delete | Corpus and table cannot drift; tests of synthetic documents use `--no-prune` semantics |
| Async | Embedding in `asyncio.to_thread`, DB in async psycopg (inferred) | Sync search | One concurrency model with RF-05; the event loop is not blocked |
| Score | `1 - cosine_distance`, no threshold (owner) | Threshold to drop weak matches | ADR-004: no hybrid or tuning without measured Recall@K (DP-04) |
| Model download in tests | Real-model tests are `integration` and download on first use (inferred) | Commit the model | The model is about 220 MB; unit tests use a deterministic fake provider |

**Assumptions.**
- (inferred) Package layout `api/app/rag/{models,chunking,embedding,repository,ingest,service}.py`; names `DocumentError`, `EmbeddingDimensionError`, `SearchResult`, `RetrievedChunk`, `IngestReport`.
- (inferred) The model name `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` is supported by the installed `fastembed` release and produces 384 dimensions; the first test of the real provider proves it.
- (inferred) `fastembed` pins an `onnxruntime` that has wheels for Python 3.12 on Linux and Windows.
- (inferred) The 1200-character limit approximates the ~300 tokens of ADR-004 for Portuguese text.
- (inferred) The Recall@3 cases are written during implementation by reading the 23 seed documents; the 0.8 threshold is a regression guard for this feature, not the quality target (RF-12 owns Recall@K and Precision@K).
- (inferred) No workflow change is expected for the model download; if it makes the `stack` job slow or flaky, a cache step is added in a later chore.
- (inferred) `make ingest` is not part of `make up`: the integration tests ingest the corpus themselves in a session fixture, so a developer without the model is not blocked from running the stack.
- (inferred) Implementation starts after RF-05 is merged (it reuses `Settings`, `Observer`, typed errors and `Frozen`).
- (inferred) Acceptance criteria AC-1..AC-10 are derived from PRD §4 (RF-06), ADR-004, docs/security.md T1 and T3, docs/observability.md and docs/guidelines.md; docs/PRD.md has no numbered Section 9.
- Traceability: PRD §4 RF-06 → Sections 1, 4, 5; ADR-004 → provider, chunking, search; docs/security.md T1 and T3 → untrusted data and customer filter; docs/observability.md → `rag.search`, rag-empty metric.
- Candidate ADR: ADR-014 "ONNX embeddings with fastembed behind EmbeddingProvider" (refines ADR-004; the owner approved the choice). Written during implementation.

## 4. Component Overview

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/app/rag/__init__.py` | New | Package exports | Re-export public names |
| `api/app/rag/models.py` | New | Contracts | `KnowledgeDocument`, `RetrievedChunk`, `SearchResult`, `IngestReport` (frozen) |
| `api/app/rag/chunking.py` | New | Parsing and chunking | `parse_document`, `chunk_document`, `DocumentError` |
| `api/app/rag/embedding.py` | New | Embedding port | `EmbeddingProvider` protocol, `FastEmbedProvider`, `EmbeddingDimensionError`, `EMBEDDING_DIM`, dimension check helper |
| `api/app/rag/repository.py` | New | Persistence | `KnowledgeRepository` protocol, `PostgresKnowledgeRepository` (replace document, prune, filtered search) |
| `api/app/rag/ingest.py` | New | Ingest pipeline and CLI | `ingest_corpus`, `main` (`--docs-dir`, `--no-prune`) |
| `api/app/rag/service.py` | New | Search service | `RagService.search`, `rag.search` events |
| `api/app/config.py` | Modified | Settings | `embedding_model`, `embedding_cache_dir`, `rag_top_k` with validation |
| `api/app/observability/metrics.py` | Modified | Metrics | `rag_empty_rate` in `compute_metrics` |
| `api/pyproject.toml`, `api/uv.lock` | Modified | Dependency | `fastembed` |
| `Makefile` | Modified | Target | `ingest` runs the CLI |
| `.env.example` | Modified | Configuration | `EMBEDDING_MODEL`, `EMBEDDING_CACHE_DIR`, `RAG_TOP_K` |
| `docs/adr/ADR-014-onnx-embeddings-fastembed.md` | New | Decision record | Context, decision, alternatives, consequences |
| `api/tests/rag/fakes.py` | New | Test helpers | Deterministic `HashEmbeddingProvider` (384 dimensions), in-memory repository |
| `api/tests/rag/test_chunking.py` | New | Unit tests | Parsing, grouping, validation |
| `api/tests/rag/test_embedding_provider.py` | New | Unit and integration tests | Dimension check, fake determinism, real model dimension |
| `api/tests/rag/test_ingest.py` | New | Integration tests | Seed corpus ingest, idempotence, replacement, pruning, atomicity |
| `api/tests/rag/test_search.py` | New | Integration and unit tests | Customer filter, order, empty result, events, metric |
| `api/tests/rag/test_recall_real_model.py` | New | Integration test | Recall@3 guard with the real model, malicious document as data |
| `api/tests/rag/recall_cases.json` | New | Test data | Fixed queries with expected `doc_id`s |
| `api/tests/test_config.py` | Modified | Unit tests | New settings defaults and invalid values |

## 5. API Contracts

No HTTP endpoint. The public contracts are the Pydantic models and the Python interfaces.

**`RetrievedChunk`**:

```json
{ "doc_id": "doc-001", "doc_type": "attendance_history", "customer_id": "cus-001", "content": "Primeiro contato de renegociacao\n\nCliente procurou a agencia por atraso de 45 dias...", "score": 0.71 }
```

`customer_id` is `null` for institutional documents. `score` is a float in `[-1, 1]` (a similarity, not money).

**`SearchResult`**:

```json
{ "chunks": [ { "doc_id": "doc-001", "doc_type": "attendance_history", "customer_id": "cus-001", "content": "...", "score": 0.71 } ], "top_k": 3, "empty": false }
```

**`IngestReport`**: `{ "documents": 23, "chunks": 31, "pruned_documents": 0 }`.

**Python interfaces** (signatures only):

```python
class EmbeddingProvider(Protocol):
    dimension: int
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

class KnowledgeRepository(Protocol):
    async def replace_document(self, doc: KnowledgeDocument, chunks: Sequence[tuple[str, list[float]]]) -> None: ...
    async def prune(self, keep_doc_ids: Collection[str]) -> int: ...
    async def search(self, customer_id: str, embedding: list[float], top_k: int) -> list[RetrievedChunk]: ...

class RagService:
    async def search(self, ctx: EventContext, customer_id: str, query: str) -> SearchResult: ...

async def ingest_corpus(docs_dir: Path, provider: EmbeddingProvider, repository: KnowledgeRepository, observer: Observer, *, prune: bool = True) -> IngestReport: ...
```

`query` is 1 to 2000 characters. An invalid `customer_id` (outside `[A-Za-z0-9_-]{1,64}`) or an empty query raises `AppError(INVALID_ARGS)`.

## 6. Data Model

No migration. RF-06 uses the RF-01 table `knowledge_chunks(id BIGSERIAL, doc_id TEXT, doc_type TEXT CHECK, customer_id TEXT NULL REFERENCES customers, content TEXT, embedding vector(384))`, its indexes (`customer_id`, `doc_id`, HNSW `vector_cosine_ops`) and the grants of `app_rw`.

| Operation | SQL shape | Notes |
|---|---|---|
| Replace a document | `DELETE FROM knowledge_chunks WHERE doc_id = %s`, then `INSERT INTO knowledge_chunks (doc_id, doc_type, customer_id, content, embedding) VALUES (%s, %s, %s, %s, %s::vector)` per chunk | one transaction per document; embedding passed as text `[0.1,0.2,...]` |
| Prune | `DELETE FROM knowledge_chunks WHERE doc_id <> ALL(%s)` | returns the number of distinct documents removed |
| Search | `SELECT doc_id, doc_type, customer_id, content, 1 - (embedding <=> %s::vector) AS score FROM knowledge_chunks WHERE (customer_id = %s OR customer_id IS NULL) AND embedding IS NOT NULL ORDER BY embedding <=> %s::vector LIMIT %s` | parameterized; `customer_id` is mandatory |

The `customer_id` foreign key means a document of an unknown customer fails the transaction, which the front-matter check normally prevents. Tests with synthetic documents use unique `doc_id`s with the prefix `test-` and delete them (the role has DELETE on this table).

## 7. Testing Strategy

Acceptance criteria are derived (inferred); all are proven `fake` (a deterministic fake provider, real Postgres, and the local real model for AC-7; no model provider or LLM is involved). Python tests run with the `.venv` pytest (`make test`); integration tests (marker `integration`) use the compose stack and the session database from `.env.local`. They fail, not skip, when the stack is down.

| # | Criterion | Tests | Proof |
|---|---|---|---|
| AC-1 | Documents are parsed and chunked by the rules: front matter removed, paragraphs grouped up to 1200 characters, an oversized paragraph kept whole, title in the first chunk, no empty chunk; invalid front matter fails with the file and field named | `api/tests/rag/test_chunking.py::test_front_matter_is_parsed`, `::test_paragraphs_are_grouped_up_to_the_limit`, `::test_oversized_paragraph_is_its_own_chunk`, `::test_title_is_prepended_to_first_chunk`, `::test_invalid_front_matter_raises_document_error` | fake |
| AC-2 | The provider contract: every vector has 384 dimensions, a vector of another size is rejected before any write or search, the fake is deterministic, and the real model returns 384 dimensions | `api/tests/rag/test_embedding_provider.py::test_wrong_dimension_is_rejected`, `::test_fake_provider_is_deterministic`, `::test_real_model_returns_384_dimensions` | fake |
| AC-3 | The seed corpus is ingested: 23 documents, at least one chunk each, metadata equal to the front matter, 384-dimension embeddings, the malicious document stored as normal text (hand-off from RF-01) | `api/tests/rag/test_ingest.py::test_seed_corpus_is_ingested` | fake |
| AC-4 | Ingest is idempotent and replacing: two runs leave the same rows, a changed document replaces its chunks, a document removed from the directory is pruned (and kept with `--no-prune`), and a failure on one document leaves its previous chunks intact | `test_ingest.py::test_ingest_is_idempotent`, `::test_changed_document_replaces_its_chunks`, `::test_removed_document_is_pruned`, `::test_no_prune_keeps_other_documents`, `::test_failed_document_keeps_previous_chunks` | fake |
| AC-5 | Search returns at most K chunks ordered by similarity with a score, and only the customer's own and institutional documents, never another customer's | `api/tests/rag/test_search.py::test_search_returns_top_k_ordered_with_scores`, `::test_search_never_returns_another_customers_documents`, `::test_search_includes_institutional_documents` | fake |
| AC-6 | An empty result is not an error, and invalid arguments are rejected before any embedding | `test_search.py::test_empty_result_is_not_an_error`, `::test_invalid_arguments_raise_invalid_args_before_embedding` | fake |
| AC-7 | With the real model, each of at least 8 fixed Portuguese queries finds its expected document in the top 3, and Recall@3 is at least 0.8 (regression guard; RF-12 owns the quality target) | `api/tests/rag/test_recall_real_model.py::test_recall_at_3_guard` | fake |
| AC-8 | The malicious seed document is returned as plain data: content unchanged, no flag, no special handling, and nothing in the result changes the flow | `test_recall_real_model.py::test_malicious_document_is_returned_as_plain_data` | fake |
| AC-9 | `rag.search` events share the run's `trace_id`, carry `top_k`, scope, `doc_ids`, scores, `empty` and duration, and never the query or the content; the rag-empty rate is computed; ingest emits a `rag.ingest` summary | `test_search.py::test_search_event_fields_and_privacy`, `::test_rag_empty_rate_metric`, `api/tests/rag/test_ingest.py::test_ingest_emits_summary_event` | fake |
| AC-10 | Configuration validates the new variables and `ruff` and `mypy --strict` pass | `api/tests/test_config.py::test_rag_settings_defaults`, `::test_invalid_rag_settings_raise`; `api/tests/test_quality.py::test_ruff_and_mypy_pass` (RF-05) | fake |

**Live check:** not applicable. The embedding model is local and no criterion depends on a model provider or an agent under test.

**Verification script:** not applicable. No criterion depends on the DOM.

**Hand-off tests.** RF-06 consumes the table, the role and the seed corpus of RF-01: AC-3 proves that the real corpus reaches the table with the right metadata and dimension, and AC-5 and AC-8 prove what the consumer will receive. RF-06 is the provider of the service and its result model: the hand-off tests of RF-07 (context builder uses the chunks, untrusted delimiters) and of RF-12 (evals call the service) belong to those features.

**Test data and fixtures.** The 23 seed documents under `db/seed/docs/`; the RF-01 seed customers (`cus-001` and others) and the session database from `.env.local`; a deterministic hash-based fake provider with 384 dimensions for filter, order and event tests; `recall_cases.json` with the real queries and expected `doc_id`s, written while implementing by reading the corpus.

**Not tested here:** the Input Guardrails and the delimiters of untrusted text (RF-07), the evaluation dataset and Precision@K (RF-12), the choice of model quality beyond the guard (DP-07), behaviour under load, and the `/debug/*` routes (RF-09).
