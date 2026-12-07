"""Test helpers: a deterministic bag-of-words embedding provider with 384 dimensions."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence

from app.rag.models import EMBEDDING_DIM


class HashEmbeddingProvider:
    """Hashes each word to a dimension and L2-normalizes: similar texts are close, offline."""

    dimension = EMBEDDING_DIM

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return [self._one(text) for text in texts]

    @staticmethod
    def _one(text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            index = int(hashlib.sha256(word.encode()).hexdigest(), 16) % EMBEDDING_DIM
            vector[index] += 1.0
        norm = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / norm for x in vector]


class WrongDimensionProvider:
    dimension = 12

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.1] * 12 for _ in texts]


class InMemoryKnowledgeRepository:
    """Stores chunks in memory and searches them by cosine similarity (vectors are normalized)."""

    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str | None, str, list[float]]] = []
        self.pruned_with: list[list[str]] = []
        self.search_calls = 0

    async def replace_document(self, doc, chunks):  # type: ignore[no-untyped-def]
        self.rows = [r for r in self.rows if r[0] != doc.doc_id]
        self.rows += [(doc.doc_id, doc.doc_type, doc.customer_id, c, v) for c, v in chunks]

    async def prune(self, keep_doc_ids):  # type: ignore[no-untyped-def]
        keep = set(keep_doc_ids)
        self.pruned_with.append(sorted(keep))
        gone = {r[0] for r in self.rows if r[0] not in keep}
        self.rows = [r for r in self.rows if r[0] in keep]
        return len(gone)

    async def search(self, customer_id, embedding, top_k):  # type: ignore[no-untyped-def]
        from app.rag.models import RetrievedChunk

        self.search_calls += 1
        visible = [r for r in self.rows if r[2] in (customer_id, None)]
        scored = sorted(
            ((sum(a * b for a, b in zip(embedding, r[4], strict=True)), r) for r in visible),
            key=lambda x: -x[0],
        )
        return [
            RetrievedChunk(doc_id=r[0], doc_type=r[1], customer_id=r[2], content=r[3], score=s)
            for s, r in scored[:top_k]
        ]
