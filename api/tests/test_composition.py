"""Composition root, demo readiness and lifespan (AC-15)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.composition import ChunkCounter, KnowledgeBootstrap, LlmUnavailable, build_deps
from app.config import load_settings
from app.errors import AppError, ErrorCode
from app.http import create_app
from app.http.links import PostgresLinkChecker
from app.llm import LLMRequest
from app.observability import InMemoryRunStore
from app.rag import KnowledgeDocument
from app.rag.repository import PostgresKnowledgeRepository
from app.session import PostgresSessionRepository
from app.workflow import WorkflowRunner
from tests.http.fakes import DB_URL, FakeLifecycle, body, client_for, headers, make_deps
from tests.rag.fakes import HashEmbeddingProvider, InMemoryKnowledgeRepository


def write_corpus(folder: Path, count: int = 2) -> Path:
    for i in range(1, count + 1):
        (folder / f"doc-90{i}.md").write_text(
            f"---\ndoc_id: doc-90{i}\ndoc_type: policy\ncustomer_id: null\n"
            f"title: Titulo {i}\n---\n\n# Titulo {i}\n\nTexto institucional numero {i}.\n",
            encoding="utf-8",
        )
    return folder


class FakeCounter:
    """Counts the chunks of the in-memory repository, like `SELECT count(*)`."""

    def __init__(self, repo: InMemoryKnowledgeRepository, error: Exception | None = None) -> None:
        self.repo, self.error = repo, error

    async def count(self) -> int:
        if self.error is not None:
            raise self.error
        return len(self.repo.rows)


def bootstrap_for(
    repo: InMemoryKnowledgeRepository, docs: Path, store: InMemoryRunStore, *,
    auto: bool = True, counter: FakeCounter | None = None,
) -> KnowledgeBootstrap:
    return KnowledgeBootstrap(
        HashEmbeddingProvider(), repo, counter or FakeCounter(repo),  # type: ignore[arg-type]
        docs, store, auto_ingest=auto,
    )


def test_build_deps_wires_the_real_adapters() -> None:
    deps = build_deps(load_settings({"DATABASE_URL": DB_URL}))
    assert isinstance(deps.runner, WorkflowRunner)
    assert isinstance(deps.links, PostgresLinkChecker)
    kinds = [type(item) for item in deps.lifecycle]
    assert kinds == [PostgresSessionRepository, PostgresKnowledgeRepository, PostgresLinkChecker]
    assert isinstance(deps.bootstrap, KnowledgeBootstrap)
    assert deps.llm_configured is False
    assert deps.settings.mcp_endpoint.endswith("/mcp")  # the MCP client points at the Go server


def test_two_apps_share_no_state() -> None:
    first = build_deps(load_settings({"DATABASE_URL": DB_URL}))
    second = build_deps(load_settings({"DATABASE_URL": DB_URL}))
    assert first.store is not second.store and first.runner is not second.runner
    assert first.lifecycle[0] is not second.lifecycle[0]
    assert create_app(first) is not create_app(second)


async def test_two_apps_keep_separate_run_stores() -> None:
    one, two = make_deps(), make_deps()
    async with client_for(one.app) as a, client_for(two.app) as b:
        response = await a.post("/messages", json=body(), headers=headers())
        trace = response.headers["X-Trace-Id"]
        other = await b.get(f"/debug/runs/{trace}", headers=headers())
    assert other.status_code == 404 and len(two.deps.store) == 0


async def test_app_starts_without_llm_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.http.health.db_reachable", lambda url: True)
    deps = build_deps(load_settings({"DATABASE_URL": DB_URL}))
    assert deps.llm_configured is False
    llm = LlmUnavailable()
    with pytest.raises(AppError) as info:
        await llm.complete(LLMRequest(system="s", user="u", response_schema={}, max_output_tokens=10))
    assert info.value.code is ErrorCode.LLM_UNAVAILABLE
    configured = build_deps(load_settings(
        {"DATABASE_URL": DB_URL, "OPENROUTER_API_KEY": "sk-or-FAKE", "LLM_MODEL": "m/x"}
    ))
    assert configured.llm_configured is True
    assert "sk-or-FAKE" not in repr(configured.settings)


async def test_healthz_reports_llm_configured_and_knowledge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.http.health.db_reachable", lambda url: True)
    rig = make_deps(llm_configured=True)
    async with client_for(rig.app) as client:
        response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok", "service": "api", "version": "0.0.0", "llm_configured": True,
        "knowledge": "ready",
    }
    store = InMemoryRunStore()
    boot = bootstrap_for(InMemoryKnowledgeRepository(), Path("."), store)
    rig = make_deps(bootstrap=boot)
    async with client_for(rig.app) as client:
        assert (await client.get("/healthz")).json()["knowledge"] == "warming"
        boot.status = "failed"
        assert (await client.get("/healthz")).json()["knowledge"] == "failed"
    monkeypatch.setattr("app.http.health.db_reachable", lambda url: False)
    async with client_for(rig.app) as client:
        down = await client.get("/healthz")
    assert down.status_code == 503
    assert down.json() == {"status": "degraded", "service": "api", "error_code": "DB_UNAVAILABLE"}


async def test_bootstrap_ingests_when_empty_and_is_idempotent(corpus_dir: Path) -> None:
    write_corpus(corpus_dir)
    repo, store = InMemoryKnowledgeRepository(), InMemoryRunStore()
    boot = bootstrap_for(repo, corpus_dir, store)
    await boot.run()
    assert boot.status == "ready"
    chunks = len(repo.rows)
    assert chunks >= 2
    done = [e for e in store.all_events() if e.event == "rag.bootstrap"]
    assert done[0].status == "ok"
    assert done[0].data["warm"] is True and done[0].data["ingested"] is True
    assert done[0].data["documents"] == 2 and done[0].data["chunks"] == chunks
    again = bootstrap_for(repo, corpus_dir, store)
    await again.run()  # a second start finds chunks and does nothing
    assert again.status == "ready" and len(repo.rows) == chunks
    last = [e for e in store.all_events() if e.event == "rag.bootstrap"][-1]
    assert last.data["ingested"] is False and last.data["chunks"] == chunks


async def test_bootstrap_never_prunes_rows_it_does_not_own(corpus_dir: Path) -> None:
    """A row written by another client while the slow ingest runs must survive it."""
    repo, store = InMemoryKnowledgeRepository(), InMemoryRunStore()
    await repo.replace_document(
        KnowledgeDocument(doc_id="test-sch-other", doc_type="policy", customer_id=None,
                          title="t", body="b"),
        [("x", [0.0] * 12)],
    )

    class EmptyAtCount:  # the count saw an empty table, the foreign row arrived afterwards
        async def count(self) -> int:
            return 0

    boot = KnowledgeBootstrap(
        HashEmbeddingProvider(), repo, EmptyAtCount(),  # type: ignore[arg-type]
        write_corpus(corpus_dir), store,
    )
    await boot.run()
    assert repo.pruned_with == []
    assert "test-sch-other" in {row[0] for row in repo.rows}


async def test_bootstrap_with_auto_ingest_off_reports_empty(corpus_dir: Path) -> None:
    repo, store = InMemoryKnowledgeRepository(), InMemoryRunStore()
    boot = bootstrap_for(repo, write_corpus(corpus_dir), store, auto=False)
    await boot.run()
    assert boot.status == "empty" and repo.rows == []


async def test_bootstrap_failure_does_not_stop_the_app(corpus_dir: Path) -> None:
    repo, store = InMemoryKnowledgeRepository(), InMemoryRunStore()
    failing = FakeCounter(repo, AppError(ErrorCode.DB_UNAVAILABLE, "no db at secret-pw"))
    boot = bootstrap_for(repo, corpus_dir, store, counter=failing)
    await boot.run()  # does not raise
    assert boot.status == "failed"
    event = next(e for e in store.all_events() if e.event == "rag.bootstrap")
    assert (event.status, event.error_code) == ("error", "DB_UNAVAILABLE")
    assert "secret-pw" not in str(event.to_dict())
    # A corpus that does not parse fails the same way, and the app still answers.
    (corpus_dir / "broken.md").write_text("no front matter", encoding="utf-8")
    broken = bootstrap_for(InMemoryKnowledgeRepository(), corpus_dir, store)
    await broken.run()
    assert broken.status == "failed"
    rig = make_deps(bootstrap=boot)
    async with client_for(rig.app) as client:
        response = await client.post("/messages", json=body(), headers=headers())
    assert response.status_code == 200


async def test_lifespan_opens_and_closes_pools() -> None:
    log: list[str] = []
    ran = asyncio.Event()

    class Boot:
        status = "warming"

        async def run(self) -> None:
            log.append("bootstrap")
            ran.set()
            await asyncio.sleep(3600)

    rig = make_deps(
        lifecycle=[FakeLifecycle("sessions", log), FakeLifecycle("knowledge", log)],
        bootstrap=Boot(),
    )
    app = rig.app
    async with app.router.lifespan_context(app):
        await asyncio.wait_for(ran.wait(), 2)
        assert log[:2] == ["open:sessions", "open:knowledge"]
    assert log[-2:] == ["close:knowledge", "close:sessions"]  # closed in reverse order


async def test_chunk_counter_reports_database_down() -> None:
    counter = ChunkCounter("postgresql://u:secret-pw@127.0.0.1:1/db", 1.0)
    with pytest.raises(AppError) as info:
        await counter.count()
    assert info.value.code is ErrorCode.DB_UNAVAILABLE
    assert "secret-pw" not in info.value.message


async def test_app_without_deps_builds_them_in_the_lifespan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`app = create_app()` reads the environment at startup, through the real ASGI protocol."""
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setattr("app.http.health.db_reachable", lambda url: True)
    rig = make_deps(llm_configured=True)
    built: list[object] = []

    def fake_build(settings: object) -> object:
        built.append(settings)
        return rig.deps

    monkeypatch.setattr("app.composition.build_deps", fake_build)
    app = create_app()
    assert built == []  # nothing is built at import or creation time
    inbox: asyncio.Queue[dict[str, str]] = asyncio.Queue()
    outbox: asyncio.Queue[dict[str, str]] = asyncio.Queue()
    task = asyncio.create_task(
        app({"type": "lifespan", "asgi": {"version": "3.0"}}, inbox.get, outbox.put)  # type: ignore[arg-type]
    )
    await inbox.put({"type": "lifespan.startup"})
    assert (await asyncio.wait_for(outbox.get(), 5))["type"] == "lifespan.startup.complete"
    assert len(built) == 1
    async with client_for(app) as client:
        assert (await client.get("/healthz")).json()["llm_configured"] is True
    await inbox.put({"type": "lifespan.shutdown"})
    assert (await asyncio.wait_for(outbox.get(), 5))["type"] == "lifespan.shutdown.complete"
    await task
