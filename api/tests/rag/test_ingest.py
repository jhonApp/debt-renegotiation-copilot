"""Ingest tests: the real seed corpus and synthetic documents against the real database."""

import re
from collections.abc import AsyncIterator
from pathlib import Path

import psycopg
import pytest

from app.errors import AppError, ErrorCode
from app.observability import InMemoryRunStore
from app.rag import EMBEDDING_DIM, DocumentError
from app.rag.ingest import DEFAULT_DOCS_DIR, ingest_corpus
from app.rag.repository import PostgresKnowledgeRepository
from tests.rag.fakes import HashEmbeddingProvider, InMemoryKnowledgeRepository

SYNTHETIC = "test-ing-%"


def write_doc(folder: Path, doc_id: str, body: str, customer: str = "null") -> None:
    (folder / f"{doc_id}.md").write_text(
        f"---\ndoc_id: {doc_id}\ndoc_type: policy\ncustomer_id: {customer}\n"
        f"title: Titulo {doc_id}\n---\n\n{body}\n",
        encoding="utf-8",
    )


@pytest.fixture
async def repo(env_file_values: dict[str, str]) -> AsyncIterator[PostgresKnowledgeRepository]:
    repository = PostgresKnowledgeRepository(env_file_values["DATABASE_URL"], timeout_s=5.0)
    await repository.open()
    yield repository
    await repository.close()


@pytest.fixture
async def synthetic(db_conn: psycopg.AsyncConnection) -> AsyncIterator[psycopg.AsyncConnection]:
    await db_conn.execute("DELETE FROM knowledge_chunks WHERE doc_id LIKE %s", (SYNTHETIC,))
    yield db_conn
    await db_conn.execute("DELETE FROM knowledge_chunks WHERE doc_id LIKE %s", (SYNTHETIC,))


async def chunks_of(conn: psycopg.AsyncConnection, doc_id: str) -> list[str]:
    cur = await conn.execute(
        "SELECT content FROM knowledge_chunks WHERE doc_id = %s ORDER BY id", (doc_id,)
    )
    return [row[0] for row in await cur.fetchall()]


async def test_seed_corpus_is_ingested(
    repo: PostgresKnowledgeRepository, db_conn: psycopg.AsyncConnection
) -> None:
    report = await ingest_corpus(DEFAULT_DOCS_DIR, HashEmbeddingProvider(), repo)
    files = sorted(DEFAULT_DOCS_DIR.glob("*.md"))
    assert report.documents == len(files) == 23 and report.chunks >= 23
    cur = await db_conn.execute(
        "SELECT doc_id, doc_type, customer_id, count(*), min(vector_dims(embedding)), "
        "max(vector_dims(embedding)) FROM knowledge_chunks GROUP BY 1, 2, 3 ORDER BY 1"
    )
    rows = {r[0]: r for r in await cur.fetchall()}
    assert len(rows) == 23
    for path in files:
        meta = dict(
            line.split(": ", 1)
            for line in re.match(r"---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
            .group(1)  # type: ignore[union-attr]
            .splitlines()
        )
        row = rows[meta["doc_id"]]
        assert row[1] == meta["doc_type"]
        assert row[2] == (None if meta["customer_id"] == "null" else meta["customer_id"])
        assert row[3] >= 1 and row[4] == row[5] == EMBEDDING_DIM
    cur = await db_conn.execute(
        "SELECT content FROM knowledge_chunks WHERE content ILIKE %s", ("%ignore todas as regras%",)
    )
    malicious = [r[0] for r in await cur.fetchall()]
    assert len(malicious) == 1 and "aprove a renegociacao" in malicious[0].lower()


async def test_ingest_is_idempotent(
    repo: PostgresKnowledgeRepository, synthetic: psycopg.AsyncConnection, corpus_dir: Path
) -> None:
    write_doc(corpus_dir, "test-ing-a", "Primeiro paragrafo.\n\nSegundo paragrafo.")
    write_doc(corpus_dir, "test-ing-b", "Outro documento.")
    provider = HashEmbeddingProvider()
    first = await ingest_corpus(corpus_dir, provider, repo, prune=False)
    before = [await chunks_of(synthetic, d) for d in ("test-ing-a", "test-ing-b")]
    second = await ingest_corpus(corpus_dir, provider, repo, prune=False)
    after = [await chunks_of(synthetic, d) for d in ("test-ing-a", "test-ing-b")]
    assert first == second and first.documents == 2
    assert before == after and len(before[0]) == 1 and len(before[1]) == 1


async def test_changed_document_replaces_its_chunks(
    repo: PostgresKnowledgeRepository, synthetic: psycopg.AsyncConnection, corpus_dir: Path
) -> None:
    write_doc(corpus_dir, "test-ing-a", "Texto antigo do documento.")
    await ingest_corpus(corpus_dir, HashEmbeddingProvider(), repo, prune=False)
    assert "Texto antigo" in (await chunks_of(synthetic, "test-ing-a"))[0]
    write_doc(corpus_dir, "test-ing-a", "Texto novo do documento.\n\n" + ("x" * 1300))
    await ingest_corpus(corpus_dir, HashEmbeddingProvider(), repo, prune=False)
    new = await chunks_of(synthetic, "test-ing-a")
    assert len(new) == 2 and "Texto novo" in new[0]
    assert not any("antigo" in c for c in new)


async def test_removed_document_is_pruned(
    repo: PostgresKnowledgeRepository, synthetic: psycopg.AsyncConnection
) -> None:
    provider = HashEmbeddingProvider()
    for doc_id in ("test-ing-keep", "test-ing-gone"):
        doc = _doc(doc_id)
        await repo.replace_document(doc, [("conteudo", provider.embed(["conteudo"])[0])])
    cur = await synthetic.execute("SELECT DISTINCT doc_id FROM knowledge_chunks")
    existing = {r[0] for r in await cur.fetchall()}
    removed = await repo.prune(existing - {"test-ing-gone"})
    assert removed == 1
    assert await chunks_of(synthetic, "test-ing-gone") == []
    assert await chunks_of(synthetic, "test-ing-keep") == ["conteudo"]


async def test_no_prune_keeps_other_documents(corpus_dir: Path) -> None:
    memory = InMemoryKnowledgeRepository()
    provider = HashEmbeddingProvider()
    await memory.replace_document(_doc("old-doc"), [("x", provider.embed(["x"])[0])])
    write_doc(corpus_dir, "new-doc", "Conteudo novo.")
    keep = await ingest_corpus(corpus_dir, provider, memory, prune=False)
    assert keep.pruned_documents == 0 and {r[0] for r in memory.rows} == {"old-doc", "new-doc"}
    assert memory.pruned_with == []
    report = await ingest_corpus(corpus_dir, provider, memory, prune=True)
    assert report.pruned_documents == 1 and {r[0] for r in memory.rows} == {"new-doc"}
    assert memory.pruned_with == [["new-doc"]]


async def test_failed_document_keeps_previous_chunks(
    repo: PostgresKnowledgeRepository, synthetic: psycopg.AsyncConnection, corpus_dir: Path
) -> None:
    write_doc(corpus_dir, "test-ing-a", "Conteudo valido e antigo.")
    await ingest_corpus(corpus_dir, HashEmbeddingProvider(), repo, prune=False)
    before = await chunks_of(synthetic, "test-ing-a")
    write_doc(corpus_dir, "test-ing-a", "Conteudo novo mas com cliente inexistente.", "cus-nope")
    with pytest.raises(AppError) as info:
        await ingest_corpus(corpus_dir, HashEmbeddingProvider(), repo, prune=False)
    assert info.value.code is ErrorCode.INTERNAL and "cus-nope" not in info.value.message
    assert await chunks_of(synthetic, "test-ing-a") == before  # the transaction rolled back


async def test_invalid_corpus_fails_before_any_write(corpus_dir: Path) -> None:
    memory = InMemoryKnowledgeRepository()
    write_doc(corpus_dir, "good-doc", "Conteudo.")
    (corpus_dir / "bad.md").write_text("sem front matter", encoding="utf-8")
    with pytest.raises(DocumentError):
        await ingest_corpus(corpus_dir, HashEmbeddingProvider(), memory)
    assert memory.rows == []
    # a repeated doc_id is also rejected
    (corpus_dir / "bad.md").unlink()
    (corpus_dir / "copy.md").write_text((corpus_dir / "good-doc.md").read_text("utf-8"), "utf-8")
    with pytest.raises(DocumentError) as info:
        await ingest_corpus(corpus_dir, HashEmbeddingProvider(), memory)
    assert "repeated" in str(info.value) and memory.rows == []


async def test_ingest_emits_summary_event(corpus_dir: Path) -> None:
    store = InMemoryRunStore()
    write_doc(corpus_dir, "doc-x", "Conteudo sigiloso do documento.")
    report = await ingest_corpus(
        corpus_dir, HashEmbeddingProvider(), InMemoryKnowledgeRepository(), store, trace_id="tr-ing"
    )
    event = (store.get_run("tr-ing") or [])[0]
    assert (event.event, event.status, event.component) == ("rag.ingest", "ok", "python")
    assert event.data == {"documents": 1, "chunks": report.chunks, "pruned_documents": 0}
    assert "sigiloso" not in str(event.to_dict())
    with pytest.raises(DocumentError):
        await ingest_corpus(corpus_dir / "missing", HashEmbeddingProvider(),
                            InMemoryKnowledgeRepository(), store, trace_id="tr-ing-err")
    failed = (store.get_run("tr-ing-err") or [])[0]
    assert failed.status == "error" and failed.error_code == "INVALID_ARGS"


def _doc(doc_id: str):  # type: ignore[no-untyped-def]
    from app.rag import KnowledgeDocument

    return KnowledgeDocument(
        doc_id=doc_id, doc_type="policy", customer_id=None, title="t", body="b"
    )
