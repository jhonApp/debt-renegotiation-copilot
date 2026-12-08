"""L4 stack: real Go MCP server, Postgres, RAG with the local model and the session repository.

Only the model is faked (`FakeLLMClient` with recorded outputs). Spies wrap the real adapters so
the tests can prove what was and was not called. Needs the compose stack up and seeded.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.composition import ChunkCounter, KnowledgeBootstrap
from app.config import Settings, load_settings
from app.context import ContextWorker
from app.contracts import MessageRequest
from app.decision import DecisionWorker
from app.http import Deps, create_app
from app.http.links import PostgresLinkChecker
from app.llm import FakeLLMClient, LLMClient
from app.mcp_client import McpClient, SdkTransport
from app.observability import CompositeObserver, InMemoryRunStore, JsonLinesObserver
from app.rag import FastEmbedProvider, RagService
from app.rag.ingest import DEFAULT_DOCS_DIR, ingest_corpus
from app.rag.repository import PostgresKnowledgeRepository
from app.session import PostgresSessionRepository, SessionRecord
from app.workflow import WorkflowRunner, build_graph
from tests.http.fakes import SpyMcp, SpyRag, SpySessions

FIXTURES = Path(__file__).parent / "fixtures" / "llm"
_PROVIDER: dict[str, FastEmbedProvider] = {}


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def provider_for(env: dict[str, str]) -> FastEmbedProvider:
    """One provider per process: loading the ONNX model takes seconds."""
    if "p" not in _PROVIDER:
        _PROVIDER["p"] = FastEmbedProvider(
            env.get("EMBEDDING_MODEL")
            or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            env.get("EMBEDDING_CACHE_DIR") or None,
        )
    return _PROVIDER["p"]


@dataclass
class E2E:
    env: dict[str, str] = field(repr=False)  # holds the database URL: never in a report
    settings: Settings = field(repr=False)
    deps: Deps
    sessions: SpySessions
    mcp: SpyMcp
    rag: SpyRag
    llm: LLMClient
    store: InMemoryRunStore
    log: list[str]
    log_stream: Any

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://test", timeout=60.0
        )

    app: Any = None

    async def post(
        self, customer: str, message: str, *, session: uuid.UUID | None = None,
        manager: str = "mgr-001",
    ) -> httpx.Response:
        payload = {
            "schema_version": "1", "session_id": str(session or uuid.uuid4()),
            "customer_id": customer, "message": message,
        }
        async with self.client() as client:
            return await client.post("/messages", json=payload, headers={"X-Manager-Id": manager})

    async def reload(self, session_id: uuid.UUID, customer: str, manager: str = "mgr-001") -> Any:
        """The session as Postgres holds it, read through a new repository instance."""
        repo = PostgresSessionRepository(self.env["DATABASE_URL"], timeout_s=5.0)
        await repo.open()
        try:
            record: SessionRecord = await repo.load(session_id, customer, manager)
            return record
        finally:
            await repo.close()

    def events(self, trace_id: str, name: str | None = None) -> list[Any]:
        run = self.store.get_run(trace_id) or []
        return [e for e in run if name is None or e.event == name]


async def build_stack(
    env: dict[str, str], llm: LLMClient, *, with_bootstrap: bool = False
) -> AsyncIterator[E2E]:
    import io

    settings = load_settings({
        "DATABASE_URL": env["DATABASE_URL"], "MCP_SERVER_URL": env["MCP_SERVER_URL"],
    })
    log: list[str] = []
    stream = io.StringIO()
    store = InMemoryRunStore()
    observer = CompositeObserver(JsonLinesObserver(stream), store)
    provider = provider_for(env)
    sessions_real = PostgresSessionRepository(settings.database_url, 5.0, observer)
    knowledge = PostgresKnowledgeRepository(settings.database_url, 5.0)
    links = PostgresLinkChecker(settings.database_url, 5.0)
    mcp = SpyMcp(
        McpClient(SdkTransport(settings.mcp_endpoint), timeout_s=10.0, max_retries=1,
                  observer=observer),
        log,
    )
    rag = SpyRag(RagService(provider, knowledge, observer, settings.rag_top_k), log)
    sessions = SpySessions(sessions_real, log)
    context = ContextWorker(sessions, mcp, rag, llm, settings, observer)  # type: ignore[arg-type]
    decision = DecisionWorker(mcp, sessions, observer)
    runner = WorkflowRunner(build_graph(context, decision, observer), observer)
    bootstrap = (
        KnowledgeBootstrap(
            provider, knowledge, ChunkCounter(settings.database_url, 5.0),
            Path(settings.rag_docs_dir), observer,
        )
        if with_bootstrap else None
    )
    deps = Deps(
        settings=settings, runner=runner, links=links, store=store, bootstrap=bootstrap,
        lifecycle=(sessions_real, knowledge, links), llm_configured=True, observer=observer,
    )
    app = create_app(deps)
    e2e = E2E(env, settings, deps, sessions, mcp, rag, llm, store, log, stream)
    e2e.app = app
    async with app.router.lifespan_context(app):
        if not with_bootstrap:  # the corpus the scenarios search (idempotent)
            await ingest_corpus(DEFAULT_DOCS_DIR, provider, knowledge)
        yield e2e


@pytest.fixture
async def stack_factory(env_file_values: dict[str, str]):  # type: ignore[no-untyped-def]
    """Build a stack around the given LLM client; every stack is closed at test end."""
    streams: list[Any] = []

    async def make(llm: LLMClient, *, with_bootstrap: bool = False) -> E2E:
        gen = build_stack(env_file_values, llm, with_bootstrap=with_bootstrap)
        stack = await gen.__anext__()
        streams.append(gen)
        return stack

    yield make
    for gen in reversed(streams):
        try:
            await gen.__anext__()
        except StopAsyncIteration:
            pass


def scripted(*names: str) -> FakeLLMClient:
    return FakeLLMClient(*(fixture_text(n) for n in names))


def message_request(session_id: uuid.UUID, customer: str, message: str) -> MessageRequest:
    return MessageRequest(session_id=session_id, customer_id=customer, message=message)
