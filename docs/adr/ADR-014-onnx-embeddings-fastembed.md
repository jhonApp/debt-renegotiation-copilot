# ADR-014 — ONNX embeddings with fastembed behind EmbeddingProvider

Status: Accepted · Date: 2026-12-07 · Refines: [ADR-004](ADR-004-simplified-rag-python.md)

## Context
ADR-004 asks for local multilingual embeddings from a sentence-transformers model behind `EmbeddingProvider`, with a configurable dimension. The `sentence-transformers` library depends on PyTorch. On a Linux CI runner the default PyTorch wheels pull gigabytes of CUDA packages, which would make `uv sync`, the `api` image and the CI `stack` job slow and heavy, for a corpus of 23 short documents.

## Decision
- The `EmbeddingProvider` port stays as ADR-004 defines it (`dimension`, `embed(texts)`).
- The local implementation is `FastEmbedProvider`, which runs the model through ONNX Runtime (`fastembed`).
- The default model is `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`: the same model family ADR-004 names, multilingual (Portuguese), 384 dimensions, matching the `vector(384)` column of `knowledge_chunks`.
- The model name and cache directory are configuration (`EMBEDDING_MODEL`, `EMBEDDING_CACHE_DIR`). The dimension is checked on every vector (`EmbeddingDimensionError`); changing it needs a new migration (DP-07).
- Everything else in ADR-004 holds: Python-side RAG, fixed corpus, manual ingest, pure vector search, top-3, customer filter, no hybrid search or reranking, RAG is never an official source.

## Alternatives
- `sentence-transformers` with PyTorch: the original wording of ADR-004; rejected for size and CI time with no gain for this corpus.
- A hosted embedding API: adds a provider, a key, network and cost to a flow that must work offline.

## Consequences
- Small dependency set and fast installs; the model (about 220 MB, quantized ONNX) is downloaded once into the cache on first use, so real-model tests need network the first time.
- A future model comparison (DP-07) means changing configuration, and a migration only if the dimension changes, then re-running ingest.
- Retrieval quality is measured, not assumed: the RF-06 guard reached Recall@3 of 0.9 on 10 fixed queries; RF-12 owns Recall@K and Precision@K.
