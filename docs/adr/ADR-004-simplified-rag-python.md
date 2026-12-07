# ADR-004 — Simplified RAG in Python

Status: Accepted · Date: 2026-12-07

## Context
We need past-attendance history and institutional policies as context. The corpus is 20–30 short fictional markdown documents.

## Decision
RAG lives in Python, not in the Go MCP server:
- Fixed corpus; manual `ingest.py` (chunk by paragraph or ~300 tokens, no sophisticated overlap).
- Table `knowledge_chunks(id, doc_id, doc_type, customer_id, content, embedding)` in pgvector.
- Pure vector search, top-3, filter `customer_id = :id OR customer_id IS NULL` (institutional docs).
- Local embeddings via sentence-transformers (multilingual, Portuguese) behind `EmbeddingProvider`; dimension configurable.
- No LangChain/LlamaIndex, hybrid search, reranking or query rewriting.
- RAG is never the official source of balance, rate, eligibility or financial rule.
- Empty result is not an error.

## Alternatives
- `search_knowledge` in Go: more moving parts, Go would need embeddings.
- Hybrid search or reranker: not justified without measured Recall@K (DP-04).

## Consequences
- Fast to build and explain; quality measured by Recall@K/Precision@K in evals.
- Retrieved text is untrusted: see [security](../security.md).
- The embedding model can change by re-running ingest (DP-07).
