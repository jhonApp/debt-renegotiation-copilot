"""Manual corpus ingest (ADR-004): `python -m app.rag.ingest` or `make ingest`.

Idempotent: every document replaces its own chunks in one transaction, and documents that left
the directory are pruned. Parsing and validation of the whole corpus happen before any write.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from app.config import load_settings
from app.errors import AppError, ErrorCode
from app.observability import EventContext, JsonLinesObserver, NullObserver, Observer, make_event
from app.rag.chunking import DocumentError, chunk_document, parse_document
from app.rag.embedding import EmbeddingProvider, FastEmbedProvider, checked_vectors
from app.rag.models import IngestReport, KnowledgeDocument
from app.rag.repository import KnowledgeRepository, PostgresKnowledgeRepository

DEFAULT_DOCS_DIR = Path(__file__).resolve().parents[3] / "db" / "seed" / "docs"


def load_corpus(docs_dir: Path) -> list[KnowledgeDocument]:
    """Parse every `*.md` file; any invalid or repeated document stops the ingest."""
    files = sorted(docs_dir.glob("*.md"))
    if not files:
        raise DocumentError(f"{docs_dir.name}: no markdown documents found")
    docs: list[KnowledgeDocument] = []
    seen: set[str] = set()
    for path in files:
        doc = parse_document(path.read_text(encoding="utf-8"), path.name)
        if doc.doc_id in seen:
            raise DocumentError(f"{path.name}: doc_id is repeated")
        seen.add(doc.doc_id)
        docs.append(doc)
    return docs


async def ingest_corpus(
    docs_dir: Path,
    provider: EmbeddingProvider,
    repository: KnowledgeRepository,
    observer: Observer | None = None,
    *,
    prune: bool = True,
    trace_id: str | None = None,
) -> IngestReport:
    sink: Observer = observer if observer is not None else NullObserver()
    ctx = EventContext(trace_id=trace_id or f"ingest-{uuid.uuid4().hex[:12]}")
    start = time.perf_counter()

    def emit(status: str, error_code: str | None = None, **data: Any) -> None:
        sink.emit(
            make_event(
                ctx, "rag.ingest", "ingest", status,
                duration_ms=int((time.perf_counter() - start) * 1000), error_code=error_code,
                **data,
            )
        )

    try:
        docs = load_corpus(docs_dir)
        chunk_count = 0
        for doc in docs:
            texts = chunk_document(doc)
            if not texts:
                continue
            vectors = checked_vectors(await asyncio.to_thread(provider.embed, texts))
            await repository.replace_document(doc, list(zip(texts, vectors, strict=True)))
            chunk_count += len(texts)
        pruned = await repository.prune([d.doc_id for d in docs]) if prune else 0
    except DocumentError:
        emit("error", ErrorCode.INVALID_ARGS.value)
        raise
    except AppError as exc:
        emit("error", exc.code.value)
        raise
    report = IngestReport(documents=len(docs), chunks=chunk_count, pruned_documents=pruned)
    emit("ok", documents=report.documents, chunks=report.chunks, pruned_documents=pruned)
    return report


async def _run(docs_dir: Path, prune: bool) -> IngestReport:
    settings = load_settings()
    provider = FastEmbedProvider(settings.embedding_model, settings.embedding_cache_dir)
    async with PostgresKnowledgeRepository(settings.database_url, settings.db_timeout_s) as repo:
        return await ingest_corpus(
            docs_dir, provider, repo, JsonLinesObserver(sys.stdout), prune=prune
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load the knowledge corpus into knowledge_chunks")
    parser.add_argument("--docs-dir", type=Path, default=DEFAULT_DOCS_DIR)
    parser.add_argument("--no-prune", action="store_true", help="keep documents not in the folder")
    args = parser.parse_args(argv)
    try:
        # psycopg async cannot run on the Windows ProactorEventLoop.
        factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
        report = asyncio.run(_run(args.docs_dir, prune=not args.no_prune), loop_factory=factory)
    except DocumentError as exc:
        print(f"ingest failed: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # the message of AppError and ConfigError carries no secrets
        print(f"ingest failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(
        f"ingested {report.documents} documents, {report.chunks} chunks, "
        f"pruned {report.pruned_documents}"
    )
    return 0


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    raise SystemExit(main())
