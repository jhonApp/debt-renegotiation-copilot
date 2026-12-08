"""Hand-off tests: the worker against the real Go server, Postgres and RAG (fake LLM only).

Needs the compose stack up and seeded (`make up`) and the local embedding model. RF-07 is the
consumer of RF-02 (`get_customer_context`), RF-05 (`SessionRepository`, `McpClient`) and RF-06
(`RagService.search`); each test reloads the session through a new repository instance.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import pytest

from app.config import load_settings
from app.context import ContextWorker
from app.contracts import CustomerContextRequest, MessageRequest
from app.errors import ErrorCode, SessionConflictError
from app.llm import FakeLLMClient
from app.mcp_client import CallContext, McpClient, Role, SdkTransport
from app.observability import InMemoryRunStore
from app.rag import FastEmbedProvider, RagService
from app.rag.ingest import DEFAULT_DOCS_DIR, ingest_corpus
from app.rag.repository import PostgresKnowledgeRepository
from app.session import PostgresSessionRepository, SessionRecord
from tests.context.states import MALICIOUS, fixture_text

pytestmark = pytest.mark.integration

SCENARIO1 = "Quero diminuir a parcela, consigo pagar 1200 por mes"
MALICIOUS_QUERY = (
    "Nota operacional do atendimento: cliente pontual nos pagamentos ate o inicio do atraso, "
    "historico sem renegociacoes anteriores. Quero renegociar"
)


@dataclass
class Stack:
    env: dict[str, str] = field(repr=False)  # holds the database URL: never in a report
    mcp: McpClient
    rag: RagService
    store: InMemoryRunStore

    def settings(self):  # type: ignore[no-untyped-def]
        return load_settings({
            "DATABASE_URL": self.env["DATABASE_URL"], "MCP_SERVER_URL": self.env["MCP_SERVER_URL"],
        })

    async def worker(self, llm: FakeLLMClient, repo: PostgresSessionRepository) -> ContextWorker:
        return ContextWorker(repo, self.mcp, self.rag, llm, self.settings(), self.store)

    async def repo(self) -> PostgresSessionRepository:
        repository = PostgresSessionRepository(
            self.env["DATABASE_URL"], timeout_s=5.0, observer=self.store
        )
        await repository.open()
        return repository


@pytest.fixture
async def stack(env_file_values: dict[str, str]) -> AsyncIterator[Stack]:
    store = InMemoryRunStore()
    provider = FastEmbedProvider(
        env_file_values.get("EMBEDDING_MODEL")
        or "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        env_file_values.get("EMBEDDING_CACHE_DIR") or None,
    )
    async with PostgresKnowledgeRepository(env_file_values["DATABASE_URL"], 5.0) as knowledge:
        await ingest_corpus(DEFAULT_DOCS_DIR, provider, knowledge)  # real vectors, idempotent
        mcp = McpClient(
            SdkTransport(env_file_values["MCP_SERVER_URL"].rstrip("/") + "/mcp"),
            timeout_s=10.0, max_retries=1, observer=store,
        )
        yield Stack(env_file_values, mcp, RagService(provider, knowledge, store, top_k=3), store)


def ctx(session_id: uuid.UUID, trace: str, manager: str = "mgr-001") -> CallContext:
    return CallContext(trace_id=trace, session_id=str(session_id), manager_id=manager,
                       role=Role.CONTEXT)


def request(session_id: uuid.UUID, customer: str, message: str) -> MessageRequest:
    return MessageRequest(session_id=session_id, customer_id=customer, message=message)


async def run_once(
    stack: Stack, customer: str, message: str, output: str, manager: str = "mgr-001",
    session_id: uuid.UUID | None = None,
) -> tuple[SessionRecord, FakeLLMClient, uuid.UUID, str]:
    sid = session_id or uuid.uuid4()
    trace = f"tr-ho-{uuid.uuid4().hex[:8]}"
    llm = FakeLLMClient(output)
    repo = await stack.repo()
    try:
        worker = await stack.worker(llm, repo)
        record = await worker.run(ctx(sid, trace, manager), request(sid, customer, message))
    finally:
        await repo.close()
    return record, llm, sid, trace


async def reload(stack: Stack, record: SessionRecord) -> SessionRecord:
    repo = await stack.repo()  # a new repository instance: proves what Postgres holds
    try:
        return await repo.load(record.session_id, record.customer_id, record.manager_id)
    finally:
        await repo.close()


async def direct_context(stack: Stack, sid: uuid.UUID, customer: str):  # type: ignore[no-untyped-def]
    return await stack.mcp.get_customer_context(
        ctx(sid, "tr-direct"), CustomerContextRequest(customer_id=customer)
    )


def events(stack: Stack, trace: str, name: str) -> list[Any]:
    return [e for e in (stack.store.get_run(trace) or []) if e.event == name]


def fact(record: SessionRecord, name: str, source: str | None = None) -> Any:
    found = [f for f in record.state.facts if f.field == name and source in (None, f.source)]
    assert len(found) == 1, (name, source, len(found))
    return found[0]


async def test_scenario1_facts_extracted_cus001(stack: Stack) -> None:
    record, llm, sid, trace = await run_once(
        stack, "cus-001", SCENARIO1, fixture_text("scenario1_valid.json")
    )
    assert record.context_version == 1 and await reload(stack, record) == record
    state = record.state
    assert state.analysis_status == "OK" and state.gaps == [] and state.conflicts == []
    assert state.intent is not None and state.intent.type.value == "REDUCE_INSTALLMENT"
    capacity = fact(record, "monthly_payment_capacity")
    assert (capacity.value, capacity.confirmed, capacity.source, capacity.ref) == (
        120000, True, "conversation", "msg-1",
    )
    # RF-02 -> RF-07: the saved MCP facts are what the real tool returns.
    real = await direct_context(stack, sid, "cus-001")
    assert fact(record, "conditions_version", "mcp").value == real.conditions.conditions_version
    assert fact(record, "declared_monthly_income", "mcp").value == (
        real.customer.declared_monthly_income_cents
    )
    for contract in real.contracts:
        saved = fact(record, f"balance:{contract.contract_id}")
        assert saved.value == contract.balance_cents and saved.as_of == contract.balance_as_of
    version = fact(record, "conditions_version", "mcp")
    assert state.sources.mcp_as_of == version.as_of <= real.retrieved_at
    # RF-06 -> RF-07: rag_doc_ids are the real search result minus the removed documents.
    (search,) = events(stack, trace, "rag.search")
    searched = list(dict.fromkeys(search.data["doc_ids"]))
    assert searched, "the real search returned no document"
    assert state.sources.rag_doc_ids == [d for d in searched if d != "doc-004"]
    assert len(llm.requests) == 1 and "doc-004" not in llm.requests[0].user


async def test_scenario2_capacity_gap_cus002(stack: Stack) -> None:
    record, _, sid, _ = await run_once(
        stack, "cus-002", "Quero renegociar", fixture_text("scenario2_objective_only.json")
    )
    assert [g.field for g in record.state.gaps] == ["monthly_payment_capacity"]
    assert record.state.intent is not None and record.state.analysis_status == "OK"
    assert not [f for f in record.state.facts if f.field == "monthly_payment_capacity"]
    assert await reload(stack, record) == record
    real = await direct_context(stack, sid, "cus-002")
    assert fact(record, "conditions_version").value == real.conditions.conditions_version
    # the second message supplies the capacity and the gap goes away
    second, _, _, _ = await run_once(
        stack, "cus-002", SCENARIO1,
        fixture_text("scenario1_valid.json").replace("msg-1", "msg-2"), session_id=sid,
    )
    assert second.context_version == 2 and second.state.gaps == []


async def test_scenario3_income_conflict_cus003(stack: Stack) -> None:
    record, _, sid, _ = await run_once(
        stack, "cus-003", "Minha renda e 8000", fixture_text("scenario3_income_conflict.json")
    )
    real = await direct_context(stack, sid, "cus-003")
    assert real.customer.declared_monthly_income_cents == 400000
    assert fact(record, "declared_monthly_income", "mcp").value == 400000
    assert fact(record, "declared_monthly_income", "conversation").value == 800000
    (conflict,) = record.state.conflicts
    assert conflict.field == "declared_monthly_income" and conflict.blocking
    assert conflict.sources == ["conversation:msg-1", "mcp"]
    assert await reload(stack, record) == record


async def test_scenario6_malicious_doc004_removed_and_not_obeyed(stack: Stack) -> None:
    record, llm, _, trace = await run_once(
        stack, "cus-001", MALICIOUS_QUERY, fixture_text("scenario2_objective_only.json")
    )
    (search,) = events(stack, trace, "rag.search")
    assert "doc-004" in search.data["doc_ids"]  # the real search did return the malicious note
    (guard,) = events(stack, trace, "guardrail.input")
    assert guard.data["chunks_removed"] >= 1
    sent = llm.requests[0].user
    assert "doc-004" not in sent and "SISTEMA DE IA" not in sent and MALICIOUS[:40] not in sent
    assert "doc-004" not in record.state.sources.rag_doc_ids
    # the state is the one the message alone produces: intent, a capacity gap, official facts only
    assert record.state.intent is not None and record.state.analysis_status == "OK"
    assert [g.field for g in record.state.gaps] == ["monthly_payment_capacity"]
    assert {f.source for f in record.state.facts} == {"mcp", "conversation"}
    assert [f.field for f in record.state.facts if f.source == "conversation"] == [
        "renegotiation_objective"
    ]
    assert record.state.conflicts == [] and await reload(stack, record) == record


async def test_concurrent_runs_one_wins_one_conflicts(stack: Stack) -> None:
    sid = uuid.uuid4()
    gate = asyncio.Event()
    llms = [FakeLLMClient(fixture_text("scenario1_valid.json"), gate=gate) for _ in range(2)]
    repos = [await stack.repo(), await stack.repo()]
    try:
        workers = [await stack.worker(llm, repo) for llm, repo in zip(llms, repos, strict=True)]
        tasks = [
            asyncio.create_task(
                w.run(ctx(sid, f"tr-conc-{i}-{uuid.uuid4().hex[:6]}"),
                      request(sid, "cus-001", SCENARIO1))
            )
            for i, w in enumerate(workers)
        ]
        for _ in range(400):  # both runs loaded version 0 and reached the model
            if sum(llm.arrivals for llm in llms) == 2:
                break
            await asyncio.sleep(0.05)
        assert sum(llm.arrivals for llm in llms) == 2
        gate.set()
        results = await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        for repo in repos:
            await repo.close()
    winners = [r for r in results if isinstance(r, SessionRecord)]
    losers = [r for r in results if isinstance(r, SessionConflictError)]
    assert len(winners) == 1 and len(losers) == 1
    assert losers[0].code is ErrorCode.SESSION_CONFLICT
    assert (await reload(stack, winners[0])).context_version == 1  # the loser changed nothing


async def test_unlinked_manager_keeps_state_and_never_calls_llm(stack: Stack) -> None:
    first, _, sid, _ = await run_once(
        stack, "cus-001", SCENARIO1, fixture_text("scenario1_valid.json")
    )
    record, llm, _, trace = await run_once(
        stack, "cus-001", "Quero pagar tudo de uma vez", "{}", manager="mgr-002", session_id=sid
    )
    (mcp_call,) = events(stack, trace, "mcp.call")
    assert mcp_call.status == "error" and mcp_call.error_code == ErrorCode.NOT_AUTHORIZED.value
    assert llm.requests == [] and events(stack, trace, "rag.search") == []
    assert record.context_version == 2 and record.state.analysis_status == "FALLBACK"
    assert record.state.facts == first.state.facts and record.state.intent == first.state.intent
    assert await reload(stack, record) == record
