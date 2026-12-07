"""Persistence of `knowledge_chunks` through the `app_rw` role (spec Section 6).

Raw parameterized SQL over psycopg 3 async. The vector travels as text with a `::vector` cast, so
no extra dependency is needed.
"""

from __future__ import annotations

import asyncio
from collections.abc import Collection, Sequence
from types import TracebackType
from typing import Any, Protocol, Self

import psycopg
from psycopg_pool import AsyncConnectionPool

from app.errors import AppError, ErrorCode
from app.rag.models import KnowledgeDocument, RetrievedChunk

_DELETE_DOC = "DELETE FROM knowledge_chunks WHERE doc_id = %s"
_INSERT = (
    "INSERT INTO knowledge_chunks (doc_id, doc_type, customer_id, content, embedding) "
    "VALUES (%s, %s, %s, %s, %s::vector)"
)
_PRUNE = "DELETE FROM knowledge_chunks WHERE doc_id <> ALL(%s) RETURNING doc_id"
_SEARCH = (
    "SELECT doc_id, doc_type, customer_id, content, 1 - (embedding <=> %s::vector) AS score "
    "FROM knowledge_chunks "
    "WHERE (customer_id = %s OR customer_id IS NULL) AND embedding IS NOT NULL "
    "ORDER BY embedding <=> %s::vector LIMIT %s"
)


def vector_literal(vector: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


class KnowledgeRepository(Protocol):
    async def replace_document(
        self, doc: KnowledgeDocument, chunks: Sequence[tuple[str, list[float]]]
    ) -> None: ...

    async def prune(self, keep_doc_ids: Collection[str]) -> int: ...

    async def search(
        self, customer_id: str, embedding: list[float], top_k: int
    ) -> list[RetrievedChunk]: ...


def _internal() -> AppError:
    return AppError(ErrorCode.INTERNAL, "internal error")


class PostgresKnowledgeRepository:
    def __init__(self, database_url: str, timeout_s: float = 5.0) -> None:
        self._timeout_s = timeout_s
        self._pool = AsyncConnectionPool(
            database_url, min_size=1, max_size=5, open=False, timeout=timeout_s
        )

    async def open(self) -> None:
        await self._pool.open(wait=True, timeout=self._timeout_s)

    async def close(self) -> None:
        await self._pool.close()

    async def __aenter__(self) -> Self:
        await self.open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def replace_document(
        self, doc: KnowledgeDocument, chunks: Sequence[tuple[str, list[float]]]
    ) -> None:
        """Delete the old chunks and insert the new ones in one transaction."""
        try:
            async with asyncio.timeout(self._timeout_s * 4), self._pool.connection() as conn:
                async with conn.transaction():
                    await conn.execute(_DELETE_DOC, (doc.doc_id,))
                    for content, vector in chunks:
                        await conn.execute(
                            _INSERT,
                            (doc.doc_id, doc.doc_type, doc.customer_id, content,
                             vector_literal(vector)),
                        )
        except (psycopg.Error, TimeoutError, OSError) as exc:
            raise _internal() from exc

    async def prune(self, keep_doc_ids: Collection[str]) -> int:
        """Delete the chunks of documents that are not in `keep_doc_ids`; return how many docs."""
        try:
            async with asyncio.timeout(self._timeout_s), self._pool.connection() as conn:
                cur = await conn.execute(_PRUNE, (list(keep_doc_ids),))
                return len({row[0] for row in await cur.fetchall()})
        except (psycopg.Error, TimeoutError, OSError) as exc:
            raise _internal() from exc

    async def search(
        self, customer_id: str, embedding: list[float], top_k: int
    ) -> list[RetrievedChunk]:
        literal = vector_literal(embedding)
        try:
            async with asyncio.timeout(self._timeout_s), self._pool.connection() as conn:
                cur = await conn.execute(_SEARCH, (literal, customer_id, literal, top_k))
                rows: list[tuple[Any, ...]] = await cur.fetchall()
        except (psycopg.Error, TimeoutError, OSError) as exc:
            raise _internal() from exc
        return [
            RetrievedChunk(
                doc_id=r[0], doc_type=r[1], customer_id=r[2], content=r[3], score=float(r[4])
            )
            for r in rows
        ]
