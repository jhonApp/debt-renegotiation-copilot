# RF-06. RAG: Implementation Plan

Spec: docs/features/RF-06-rag/spec.md · Complexity: medium · Phases: 3

## Prerequisites

- RF-01 and RF-05 are `success` and merged into `main` (schema with `knowledge_chunks`, the 23 seed documents, role `app_rw`, and the Python core: `Settings`, `Observer`, `EventContext`, typed errors, `Frozen`, `PostgresSessionRepository` as the pattern). No other feature is pending.
- The `dependencies` gate fires: `fastembed` (and its transitive `onnxruntime`) is new. The `gate-approver` escalates it and the owner approves by hand. No migration (`schema` gate does not fire). The `security` gate fires if its paths change: the search enforces the per-customer filter (docs/security.md T3), so expect an escalation.
- The `adr` gate may fire for ADR-014; an ADR that only refines ADR-004 is written by this feature (the owner approved the choice).
- Python tests run with the `.venv` (`make test`); integration tests need the compose stack up with this session's database and ports from `.env.local` (see the global environment rules). Run `make seed` first. The real-model tests download the model (about 220 MB) on first use into `EMBEDDING_CACHE_DIR` or the default cache.
- No LLM key and no live check are needed.
- Commit convention: English messages, one commit per phase, feature branch `feat/RF-06-rag`, pull request into `main` with CI green (docs/adr/ADR-013-ci-cd-github-actions.md).

## Phase 1: Configuration, models, chunking and the embedding port

Goal: the RAG package has validated settings, typed models, document parsing and chunking, and an `EmbeddingProvider` with a local ONNX implementation and a dimension guard, all testable without a database.

Covers: RF-06; AC-1, AC-2, AC-10.

1. **Dependency and configuration** - Add `fastembed`, the three new settings with validation and defaults, and `.env.example` entries (spec Sections 1 and 4).
2. **RAG models** - Define the frozen document, retrieved-chunk, search-result and ingest-report models (spec Section 5).
3. **Parsing and chunking** - Implement the front-matter validation with `DocumentError` and the paragraph grouping rules (spec Section 1, Business Rules).
4. **Embedding port and provider** - Define `EmbeddingProvider`, the `FastEmbedProvider` with lazy model loading, the 384-dimension guard and a deterministic fake for tests (spec Sections 1 and 3).

Done when: `api/tests/rag/test_chunking.py::test_front_matter_is_parsed`, `::test_paragraphs_are_grouped_up_to_the_limit`, `::test_oversized_paragraph_is_its_own_chunk`, `::test_title_is_prepended_to_first_chunk`, `::test_invalid_front_matter_raises_document_error`, `api/tests/rag/test_embedding_provider.py::test_wrong_dimension_is_rejected`, `::test_fake_provider_is_deterministic`, `::test_real_model_returns_384_dimensions`, `api/tests/test_config.py::test_rag_settings_defaults`, `::test_invalid_rag_settings_raise` and `api/tests/test_quality.py::test_ruff_and_mypy_pass` pass.

## Phase 2: Repository and ingest

Goal: the corpus in `db/seed/docs` is loaded into `knowledge_chunks` idempotently with real embeddings, by a command and by a function the tests can call.

Covers: RF-06; AC-3, AC-4 and the ingest part of AC-9.

5. **Knowledge repository** - Implement the PostgreSQL repository with the per-document replace transaction, the pruning query and the filtered cosine search, through the `app_rw` role and the call timeout (spec Section 6).
6. **Ingest pipeline** - Compose parsing, chunking, embedding and the repository into an idempotent ingest with pruning and the `rag.ingest` summary event (spec Section 1).
7. **Command and Makefile** - Add the module entry point with its options and wire `make ingest` (spec Section 4).
8. **Ingest tests** - Test the real seed corpus, idempotence, replacement, pruning, the `--no-prune` behaviour, failure atomicity and the summary event against the real database (spec Section 7).

Done when: `api/tests/rag/test_ingest.py::test_seed_corpus_is_ingested`, `::test_ingest_is_idempotent`, `::test_changed_document_replaces_its_chunks`, `::test_removed_document_is_pruned`, `::test_no_prune_keeps_other_documents`, `::test_failed_document_keeps_previous_chunks` and `::test_ingest_emits_summary_event` pass.

## Phase 3: Search service, observability and retrieval quality

Goal: a caller can search the knowledge base for a customer and get the top chunks with scores, with the customer isolation, the empty-result behaviour, the events and the metric proven, and a retrieval guard run with the real model.

Covers: RF-06; AC-5, AC-6, AC-7, AC-8, AC-9 (search part).

9. **Search service** - Implement `RagService.search`: argument validation, query embedding in a worker thread, the filtered search, the typed result and the empty-is-not-an-error rule (spec Sections 1 and 5).
10. **Events and metric** - Emit `rag.search` without query or content and add the rag-empty rate to the metrics (spec Section 1; docs/observability.md).
11. **Search and isolation tests** - Test order and scores, the customer filter, the institutional documents, the empty result, the argument checks, the event fields and privacy, and the metric (spec Section 7).
12. **Recall guard and ADR** - Add the fixed recall cases and the real-model Recall@3 test, the malicious-document-as-data test, and write ADR-014 (spec Sections 3 and 7).

Done when: `api/tests/rag/test_search.py::test_search_returns_top_k_ordered_with_scores`, `::test_search_never_returns_another_customers_documents`, `::test_search_includes_institutional_documents`, `::test_empty_result_is_not_an_error`, `::test_invalid_arguments_raise_invalid_args_before_embedding`, `::test_search_event_fields_and_privacy`, `::test_rag_empty_rate_metric`, `api/tests/rag/test_recall_real_model.py::test_recall_at_3_guard` and `::test_malicious_document_is_returned_as_plain_data` pass. Live check: not applicable.
