"""Frozen models of the RAG package (spec Section 5)."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, StrictFloat

from app.contracts.common import Frozen, Id

DocType = Literal["attendance_history", "policy", "manual"]
EMBEDDING_DIM = 384  # must match vector(384) in db/migrations/004_knowledge_chunks.sql


class KnowledgeDocument(Frozen):
    """A corpus document after front-matter validation. `customer_id` is None for institutional."""

    doc_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    doc_type: DocType
    customer_id: Id | None
    title: str = Field(min_length=1)
    body: str


class RetrievedChunk(Frozen):
    """Retrieved text is untrusted data: it is returned unchanged and never interpreted."""

    doc_id: str
    doc_type: DocType
    customer_id: str | None
    content: str
    score: StrictFloat  # 1 - cosine distance


class SearchResult(Frozen):
    chunks: list[RetrievedChunk]
    top_k: int = Field(ge=1)
    empty: bool


class IngestReport(Frozen):
    documents: int = Field(ge=0)
    chunks: int = Field(ge=0)
    pruned_documents: int = Field(ge=0)
