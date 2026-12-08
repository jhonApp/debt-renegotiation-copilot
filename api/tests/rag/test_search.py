"""Search tests: customer filter, order, empty result, events and metric."""

import json
from collections.abc import AsyncIterator

import psycopg
import pytest

from app.errors import AppError, ErrorCode
from app.observability import EventContext, InMemoryRunStore, compute_metrics
from app.rag import KnowledgeDocument, RagService
from app.rag.repository import PostgresKnowledgeRepository
from tests.rag.fakes import HashEmbeddingProvider, InMemoryKnowledgeRepository

PREFIX = "test-sch-%"
CTX = EventContext(trace_id="tr-rag-1", session_id="s-1", manager_id="mgr-001")


def doc(doc_id: str, customer: str | None) -> KnowledgeDocument:
    return KnowledgeDocument(
        doc_id=doc_id, doc_type="attendance_history" if customer else "policy",
        customer_id=customer, title="t", body="b",
    )


@pytest.fixture
async def repo(env_file_values: dict[str, str]) -> AsyncIterator[PostgresKnowledgeRepository]:
    # Exact scan: these tests check ordering, scores and filters, not the approximate index, whose
    # recall on a table shared with the real corpus (other clients, dead tuples) is not theirs to test.
    url = env_file_values["DATABASE_URL"]
    url += ("&" if "?" in url else "?") + "options=-c%20enable_indexscan%3Doff"
    repository = PostgresKnowledgeRepository(url, timeout_s=5.0)
    await repository.open()
    yield repository
    await repository.close()


@pytest.fixture
async def seeded(
    repo: PostgresKnowledgeRepository, db_conn: psycopg.AsyncConnection
) -> AsyncIterator[HashEmbeddingProvider]:
    """Synthetic documents with very distinctive words, next to whatever the table holds."""
    provider = HashEmbeddingProvider()
    texts = {
        ("test-sch-exact", "cus-001"): "alfa beta gama delta",
        ("test-sch-near", "cus-001"): "alfa beta gama zeta",
        ("test-sch-far", "cus-001"): "alfa eta teta iota kappa",
        ("test-sch-other", "cus-002"): "quartzo laranja zebra marmore",
        ("test-sch-mine", "cus-001"): "quartzo laranja zebra basalto",
        ("test-sch-inst", None): "ametista turquesa jaspe opala",
    }
    await db_conn.execute("DELETE FROM knowledge_chunks WHERE doc_id LIKE %s", (PREFIX,))
    for (doc_id, customer), text in texts.items():
        await repo.replace_document(doc(doc_id, customer), [(text, provider.embed([text])[0])])
    yield provider
    await db_conn.execute("DELETE FROM knowledge_chunks WHERE doc_id LIKE %s", (PREFIX,))


async def test_search_returns_top_k_ordered_with_scores(
    repo: PostgresKnowledgeRepository, seeded: HashEmbeddingProvider,
    db_conn: psycopg.AsyncConnection,
) -> None:
    result = await RagService(seeded, repo, top_k=3).search(CTX, "cus-001", "alfa beta gama delta")
    assert len(result.chunks) == 3 and result.top_k == 3 and not result.empty
    rows = await (await db_conn.execute(
        "SELECT doc_id FROM knowledge_chunks WHERE doc_id LIKE %s ORDER BY doc_id", (PREFIX,)
    )).fetchall()
    got = [c.doc_id for c in result.chunks[:2]]
    assert got == ["test-sch-exact", "test-sch-near"], (
        f"got {got}; fixture rows in the table now: {[r[0] for r in rows]}"
    )
    scores = [c.score for c in result.chunks]
    assert scores == sorted(scores, reverse=True)
    assert scores[0] == pytest.approx(1.0, abs=1e-6) and 0.5 < scores[1] < 1.0
    assert result.chunks[0].content == "alfa beta gama delta"
    smaller = await RagService(seeded, repo, top_k=1).search(CTX, "cus-001", "alfa beta gama delta")
    assert [c.doc_id for c in smaller.chunks] == ["test-sch-exact"]


async def test_search_never_returns_another_customers_documents(
    repo: PostgresKnowledgeRepository, seeded: HashEmbeddingProvider
) -> None:
    service = RagService(seeded, repo, top_k=10)
    query = "quartzo laranja zebra marmore"  # the exact words of a cus-002 document
    mine = await service.search(CTX, "cus-001", query)
    assert "test-sch-other" not in {c.doc_id for c in mine.chunks}
    assert all(c.customer_id in ("cus-001", None) for c in mine.chunks)
    assert mine.chunks[0].doc_id == "test-sch-mine"  # the best visible match
    theirs = await service.search(CTX, "cus-002", query)
    assert theirs.chunks[0].doc_id == "test-sch-other"
    assert all(c.customer_id in ("cus-002", None) for c in theirs.chunks)


async def test_search_includes_institutional_documents(
    repo: PostgresKnowledgeRepository, seeded: HashEmbeddingProvider
) -> None:
    service = RagService(seeded, repo, top_k=3)
    for customer in ("cus-001", "cus-002", "cus-005"):
        result = await service.search(CTX, customer, "ametista turquesa jaspe opala")
        assert result.chunks[0].doc_id == "test-sch-inst"
        assert result.chunks[0].customer_id is None


async def test_empty_result_is_not_an_error() -> None:
    service = RagService(HashEmbeddingProvider(), InMemoryKnowledgeRepository(), top_k=3)
    result = await service.search(CTX, "cus-001", "qualquer consulta")
    assert result.chunks == [] and result.empty is True and result.top_k == 3
    only_other = InMemoryKnowledgeRepository()
    provider = HashEmbeddingProvider()
    await only_other.replace_document(doc("d-other", "cus-002"), [("texto", provider.embed(["texto"])[0])])
    assert (await RagService(provider, only_other).search(CTX, "cus-001", "texto")).empty


async def test_invalid_arguments_raise_invalid_args_before_embedding() -> None:
    provider = HashEmbeddingProvider()
    memory = InMemoryKnowledgeRepository()
    service = RagService(provider, memory)
    for customer, query in (
        ("cus 001", "consulta"), ("", "consulta"), ("a" * 65, "consulta"),
        ("cus-001", ""), ("cus-001", "   "), ("cus-001", "x" * 2001),
    ):
        with pytest.raises(AppError) as info:
            await service.search(CTX, customer, query)
        assert info.value.code is ErrorCode.INVALID_ARGS
    assert provider.calls == 0 and memory.search_calls == 0


async def test_search_event_fields_and_privacy() -> None:
    store = InMemoryRunStore()
    provider = HashEmbeddingProvider()
    memory = InMemoryKnowledgeRepository()
    secret = "frase sigilosa sobre divida"
    await memory.replace_document(doc("d-1", "cus-001"), [(secret, provider.embed([secret])[0])])
    await RagService(provider, memory, store, top_k=3).search(CTX, "cus-001", secret)
    with pytest.raises(AppError):
        await RagService(provider, memory, store).search(CTX, "bad id", "consulta")
    ok, bad = store.get_run("tr-rag-1") or []
    assert (ok.event, ok.status, ok.component, ok.step) == ("rag.search", "ok", "python", "rag")
    assert ok.trace_id == "tr-rag-1" and ok.customer_id == "cus-001" and ok.session_id == "s-1"
    assert ok.duration_ms is not None
    assert ok.data["top_k"] == 3 and ok.data["scope"] == "customer_and_institutional"
    assert ok.data["doc_ids"] == ["d-1"] and ok.data["empty"] is False
    assert ok.data["scores"] == [pytest.approx(1.0)]
    text = json.dumps(ok.to_dict())
    assert "sigilosa" not in text and "divida" not in text  # neither the query nor the content
    assert bad.status == "error" and bad.error_code == "INVALID_ARGS"


async def test_rag_empty_rate_metric() -> None:
    store = InMemoryRunStore()
    provider = HashEmbeddingProvider()
    memory = InMemoryKnowledgeRepository()
    service = RagService(provider, memory, store)
    await service.search(CTX, "cus-001", "primeira consulta")  # empty table
    await memory.replace_document(doc("d-1", "cus-001"), [("texto", provider.embed(["texto"])[0])])
    await service.search(CTX, "cus-001", "texto")
    await service.search(CTX, "cus-002", "texto")  # not visible to cus-002
    await service.search(CTX, "cus-001", "texto")
    rate = compute_metrics(store)["rag_empty_rate"]
    assert rate == {"searches": 4, "empty": 2, "empty_rate": 0.5}
    assert compute_metrics(InMemoryRunStore())["rag_empty_rate"]["empty_rate"] == 0.0
