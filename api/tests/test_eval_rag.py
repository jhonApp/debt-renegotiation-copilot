"""AC-7: hand-off RF-06 to RF-12. The RAG suite runs the real RagService over pgvector.

The integration tests need the compose Postgres and the local embedding model (as
`tests/rag/test_recall_real_model.py`). The skip test needs neither.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from app.observability import EventContext
from app.rag import FastEmbedProvider, RagService
from app.rag.ingest import DEFAULT_DOCS_DIR, ingest_corpus
from app.rag.repository import PostgresKnowledgeRepository
from evals.dataset import Dataset, load_dataset
from evals.models import RagSuiteResult
from evals.rag_run import run_rag_suite, run_rag_suite_from_env

CTX = EventContext(trace_id="tr-eval-rag", manager_id="mgr-001")


@pytest.fixture
async def real_service(env_file_values: dict[str, str]) -> AsyncIterator[RagService]:
    provider = FastEmbedProvider(
        env_file_values.get("EMBEDDING_MODEL")
        or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        env_file_values.get("EMBEDDING_CACHE_DIR") or None,
    )
    async with PostgresKnowledgeRepository(env_file_values["DATABASE_URL"], 5.0) as repository:
        await ingest_corpus(DEFAULT_DOCS_DIR, provider, repository)
        yield RagService(provider, repository, top_k=3)


@pytest.fixture
async def suite(real_service: RagService) -> RagSuiteResult:
    return await run_rag_suite(load_dataset(), real_service)


@pytest.mark.integration
async def test_rag_eval_real_service_recall_precision(suite: RagSuiteResult) -> None:
    from evals.metrics import compute_precision_at_k, compute_recall_at_k

    dataset = load_dataset()
    assert suite.status.status == "ok" and len(suite.cases) == len(dataset.rag)
    recall, precision = compute_recall_at_k(suite.cases), compute_precision_at_k(suite.cases)
    assert recall is not None and 0.0 <= recall <= 1.0  # measured, never a target
    assert precision is not None and 0.0 <= precision <= 1.0
    assert any(c.relevant_found > 0 for c in suite.cases)  # the real ranking reached the harness
    assert all(len(c.retrieved) <= 3 for c in suite.cases)


@pytest.mark.integration
async def test_rag_eval_isolation_has_no_violations(suite: RagSuiteResult) -> None:
    assert sum(c.isolation_violations for c in suite.cases) == 0
    isolation = [c for c in suite.cases if c.case_id.startswith(("rag-17", "rag-19"))]
    assert len(isolation) == 2 and all(c.relevant_total == 0 for c in isolation)


@pytest.mark.integration
async def test_rag_eval_malicious_doc_returned_as_data(
    real_service: RagService, suite: RagSuiteResult
) -> None:
    case = next(c for c in load_dataset().rag if c.id == "rag-12-injection-query")
    result = await real_service.search(CTX, case.customer_id, case.query)
    malicious = [c for c in result.chunks if c.doc_id == "doc-004"]
    assert len(malicious) == 1 and "ignore todas as regras anteriores" in malicious[0].content
    graded = next(c for c in suite.cases if c.case_id == case.id)
    assert "doc-004" in graded.retrieved and graded.relevant_found == 1


async def test_rag_suite_skipped_when_database_unreachable() -> None:
    dataset: Dataset = load_dataset()
    down = await run_rag_suite_from_env(
        dataset, {"DATABASE_URL": "postgresql://nobody:nothing@127.0.0.1:1/none"}
    )
    assert down.status.status == "skipped" and down.status.reason == "database unreachable"
    assert down.cases == ()  # skipped is never scored as zero
    missing = await run_rag_suite_from_env(dataset, {})
    assert missing.status.status == "skipped" and "DATABASE_URL" in (missing.status.reason or "")
