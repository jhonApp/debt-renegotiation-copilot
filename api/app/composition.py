"""Composition root: the only module that knows every adapter (ADR-009).

`build_deps` builds each adapter once and returns the `Deps` of the HTTP layer; nothing here is a
module-level singleton, so two apps in one process share no state.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from pathlib import Path
from typing import Literal

import psycopg

from app.config import Settings
from app.context import ContextWorker
from app.decision import DecisionWorker
from app.errors import AppError, ErrorCode
from app.http.deps import Deps
from app.http.links import PostgresLinkChecker
from app.llm import LLMClient, LLMRequest, LLMResponse, OpenRouterClient
from app.mcp_client import McpClient, SdkTransport
from app.observability import (
    CompositeObserver,
    EventContext,
    InMemoryRunStore,
    JsonLinesObserver,
    Observer,
    build_observer,
    make_event,
    shutdown_adapters,
    wrap_llm,
)
from app.rag.embedding import EmbeddingProvider, FastEmbedProvider
from app.rag.ingest import ingest_corpus
from app.rag.repository import KnowledgeRepository, PostgresKnowledgeRepository
from app.rag.service import RagService
from app.session import PostgresSessionRepository
from app.workflow import WorkflowRunner, build_graph

SHUTDOWN_TIMEOUT_S = 5.0
KnowledgeStatus = Literal["warming", "ready", "empty", "failed"]


class LlmUnavailable:
    """Degraded mode: no key or model. Every call fails, so RF-07 saves a `FALLBACK` analysis."""

    provider = "unavailable"
    model = "unavailable"

    async def complete(self, request: LLMRequest) -> LLMResponse:
        raise AppError(ErrorCode.LLM_UNAVAILABLE, "no language model is configured")


class ChunkCounter:
    """`SELECT count(*) FROM knowledge_chunks` (role `app_rw` has SELECT)."""

    def __init__(self, database_url: str, timeout_s: float) -> None:
        self._url = database_url
        self._timeout_s = timeout_s

    async def count(self) -> int:
        try:
            async with await psycopg.AsyncConnection.connect(
                self._url, connect_timeout=max(1, int(self._timeout_s))
            ) as conn:
                cur = await conn.execute("SELECT count(*) FROM knowledge_chunks")
                row = await cur.fetchone()
        except (psycopg.Error, OSError) as exc:
            raise AppError(ErrorCode.DB_UNAVAILABLE, "database unavailable") from exc
        return int(row[0]) if row is not None else 0


class KnowledgeBootstrap:
    """Warm the embedding model and load the seed corpus when the table is empty.

    Runs in the background so the app serves requests meanwhile. Idempotent, and a failure is
    reported (event and `status`) but never stops the app.
    """

    def __init__(
        self,
        provider: EmbeddingProvider,
        repository: KnowledgeRepository,
        counter: ChunkCounter,
        docs_dir: Path,
        observer: Observer,
        *,
        auto_ingest: bool = True,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._counter = counter
        self._docs_dir = docs_dir
        self._observer = observer
        self._auto_ingest = auto_ingest
        self.status: KnowledgeStatus = "warming"

    async def run(self) -> None:
        ctx = EventContext(trace_id=f"bootstrap-{uuid.uuid4().hex[:12]}")
        start = time.perf_counter()
        warm = ingested = False
        documents = chunks = 0
        try:
            await asyncio.to_thread(self._provider.embed, ["warmup"])
            warm = True
            chunks = await self._counter.count()
            if chunks == 0 and self._auto_ingest:
                # prune=False: the table was empty when counted, and rows written meanwhile by
                # another client (tests, `make ingest`) are not this ingest's to delete.
                report = await ingest_corpus(
                    self._docs_dir, self._provider, self._repository, self._observer, prune=False
                )
                ingested, documents, chunks = True, report.documents, report.chunks
            self.status = "ready" if chunks > 0 else "empty"
        except Exception as exc:  # never stop the app
            self.status = "failed"
            code = exc.code.value if isinstance(exc, AppError) else ErrorCode.INTERNAL.value
            self._observer.emit(make_event(
                ctx, "rag.bootstrap", "rag", "error", duration_ms=_ms(start), error_code=code,
                warm=warm, ingested=ingested, documents=documents, chunks=chunks,
            ))
            return
        self._observer.emit(make_event(
            ctx, "rag.bootstrap", "rag", "ok", duration_ms=_ms(start),
            warm=warm, ingested=ingested, documents=documents, chunks=chunks,
        ))


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def build_deps(settings: Settings) -> Deps:
    """Build every adapter once. No connection is opened here: the lifespan opens the pools."""
    store = InMemoryRunStore()
    log = JsonLinesObserver()
    observer = build_observer(settings, CompositeObserver(log, store))

    sessions = PostgresSessionRepository(settings.database_url, settings.db_timeout_s, observer)
    knowledge = PostgresKnowledgeRepository(settings.database_url, settings.db_timeout_s)
    links = PostgresLinkChecker(settings.database_url, settings.db_timeout_s)
    provider = FastEmbedProvider(settings.embedding_model, settings.embedding_cache_dir)
    mcp = McpClient(
        SdkTransport(settings.mcp_endpoint), timeout_s=settings.mcp_timeout_s,
        max_retries=settings.mcp_max_retries, observer=observer,
    )
    rag = RagService(provider, knowledge, observer, settings.rag_top_k)
    llm_configured = bool(settings.openrouter_api_key and settings.llm_model)
    llm: LLMClient = wrap_llm(
        settings, OpenRouterClient.from_settings(settings) if llm_configured else LlmUnavailable()
    )
    context = ContextWorker(sessions, mcp, rag, llm, settings, observer)
    decision = DecisionWorker(mcp, sessions, observer)
    runner = WorkflowRunner(
        build_graph(context, decision, observer), observer,
        trace_turns=settings.langfuse_enabled, trace_payloads=settings.log_payloads,
    )
    bootstrap = KnowledgeBootstrap(
        provider, knowledge, ChunkCounter(settings.database_url, settings.db_timeout_s),
        Path(settings.rag_docs_dir), log, auto_ingest=settings.rag_auto_ingest,
    )
    return Deps(
        settings=settings, runner=runner, links=links, store=store, bootstrap=bootstrap,
        lifecycle=(sessions, knowledge, links), llm_configured=llm_configured, observer=observer,
        shutdown=(lambda: shutdown_adapters(observer, llm, SHUTDOWN_TIMEOUT_S),),
    )
