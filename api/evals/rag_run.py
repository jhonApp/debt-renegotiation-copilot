"""RAG suite: the real `RagService` over the seed corpus, graded against labelled doc ids.

Retrieval is deterministic, so every case runs once. When the database or the embedding model is
not available the suite is `skipped` with a reason, never failed and never scored as zero.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from app.config import DEFAULT_EMBEDDING_MODEL
from app.errors import AppError
from app.observability import EventContext
from app.rag import FastEmbedProvider, RagService
from app.rag.ingest import ingest_corpus
from app.rag.models import SearchResult
from app.rag.repository import PostgresKnowledgeRepository
from evals.dataset import DEFAULT_DOCS_DIR, Dataset
from evals.graders import Retrieved, grade_retrieval
from evals.models import RagCaseResult, RagSuiteResult, SplitFilter, SuiteStatus

K = 3
DB_TIMEOUT_S = 5.0


class Searcher(Protocol):
    async def search(self, ctx: EventContext, customer_id: str, query: str) -> SearchResult: ...


def skipped(reason: str) -> RagSuiteResult:
    return RagSuiteResult(status=SuiteStatus("skipped", reason))


async def run_rag_suite(
    dataset: Dataset, service: Searcher, split: SplitFilter = "all"
) -> RagSuiteResult:
    results: list[RagCaseResult] = []
    for case in dataset.rag:
        if split != "all" and case.split != split:
            continue
        found = await service.search(
            EventContext(trace_id=f"ev-{case.id}", manager_id="mgr-001"), case.customer_id,
            case.query,
        )
        grade = grade_retrieval(
            [Retrieved(c.doc_id, c.customer_id) for c in found.chunks], case.relevant,
            case.customer_id, case.forbidden_customers, K,
        )
        results.append(RagCaseResult(
            case_id=case.id, split=case.split, relevant_total=grade.relevant_total,
            relevant_found=grade.relevant_found, retrieved_total=grade.retrieved_total,
            isolation_violations=grade.isolation_violations,
            retrieved=tuple(c.doc_id for c in found.chunks[:K]), passed=grade.passed,
        ))
    return RagSuiteResult(status=SuiteStatus("ok"), cases=tuple(results))


async def run_rag_suite_from_env(
    dataset: Dataset, env: Mapping[str, str], split: SplitFilter = "all",
    docs_dir: Path = DEFAULT_DOCS_DIR,
) -> RagSuiteResult:
    """Precheck, ingest the seed corpus (idempotent) and run the suite."""
    database_url = env.get("DATABASE_URL", "").strip()
    if not database_url:
        return skipped("DATABASE_URL is missing")
    provider = FastEmbedProvider(
        env.get("EMBEDDING_MODEL", "").strip() or DEFAULT_EMBEDDING_MODEL,
        env.get("EMBEDDING_CACHE_DIR", "").strip() or None,
    )
    repository = PostgresKnowledgeRepository(database_url, DB_TIMEOUT_S)
    try:
        await repository.open()
    except Exception:  # noqa: BLE001 - the reason is fixed text: a URL may hold a password
        return skipped("database unreachable")
    try:
        try:
            await ingest_corpus(docs_dir, provider, repository)
        except AppError as exc:
            return skipped(
                "embedding model unavailable" if "embedding" in exc.message else "database error"
            )
        return await run_rag_suite(dataset, RagService(provider, repository, top_k=K), split)
    finally:
        await repository.close()
