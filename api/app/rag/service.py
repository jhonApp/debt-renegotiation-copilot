"""Search service: embed the query, search for the customer, return typed chunks (ADR-004).

Retrieved text is untrusted data. It is returned unchanged; marking it as untrusted before it
reaches the LLM is the job of the RF-07 guardrails.
"""

from __future__ import annotations

import asyncio
import dataclasses
import re
import time
from typing import Any

from app.errors import AppError, ErrorCode
from app.observability import EventContext, NullObserver, Observer, make_event, note_step
from app.rag.embedding import EmbeddingProvider, checked_vectors
from app.rag.models import SearchResult
from app.rag.repository import KnowledgeRepository

MAX_QUERY_CHARS = 2000
SCOPE = "customer_and_institutional"
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class RagService:
    def __init__(
        self,
        provider: EmbeddingProvider,
        repository: KnowledgeRepository,
        observer: Observer | None = None,
        top_k: int = 3,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._observer: Observer = observer if observer is not None else NullObserver()
        self._top_k = top_k

    async def search(self, ctx: EventContext, customer_id: str, query: str) -> SearchResult:
        """Top-K chunks visible to `customer_id` (own and institutional). Empty is not an error."""
        event_ctx = dataclasses.replace(ctx, customer_id=customer_id)
        start = time.perf_counter()
        note_step("rag.search", query, None)  # step-level tracing: query text, payloads only

        def emit(status: str, error_code: str | None = None, **data: Any) -> None:
            self._observer.emit(
                make_event(
                    event_ctx, "rag.search", "rag", status,
                    duration_ms=int((time.perf_counter() - start) * 1000),
                    error_code=error_code, top_k=self._top_k, scope=SCOPE, **data,
                )
            )

        try:
            if not _ID.match(customer_id):
                raise AppError(ErrorCode.INVALID_ARGS, "invalid arguments: customer_id")
            if not query.strip() or len(query) > MAX_QUERY_CHARS:
                raise AppError(ErrorCode.INVALID_ARGS, "invalid arguments: query")
            vector = checked_vectors(await asyncio.to_thread(self._provider.embed, [query]))[0]
            chunks = await self._repository.search(customer_id, vector, self._top_k)
        except AppError as exc:
            emit("error", exc.code.value)
            raise
        result = SearchResult(chunks=chunks, top_k=self._top_k, empty=not chunks)
        emit(
            "ok",
            doc_ids=[c.doc_id for c in chunks],
            scores=[round(c.score, 4) for c in chunks],
            empty=result.empty,
        )
        return result
