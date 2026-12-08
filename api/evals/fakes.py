"""Case-driven doubles that let the real `ContextWorker` run on a dataset case (spec Section 1).

Nothing in `app/` changes: the worker already takes its repository, MCP client, RAG and model
through `Protocol` ports. These classes satisfy those ports from the labelled case.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.contracts import (
    CustomerContextRequest,
    CustomerContextResponse,
    DecisionResponse,
    Fact,
    Intent,
    Objective,
    ValidatedContextState,
    empty_state,
)
from app.llm import LLMClient, LLMRequest, LLMResponse
from app.mcp_client import CallContext
from app.observability import EventContext
from app.rag.models import DocType, RetrievedChunk, SearchResult
from app.session import SessionRecord
from evals.budget import CostGuard
from evals.models import AnalyzerCase

NOW = datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)
NAMES = {
    "cus-001": "Ana Exemplo Souza", "cus-002": "Bruno Teste Lima", "cus-003": "Carla Modelo Alves",
    "cus-004": "Diego Amostra Reis", "cus-005": "Elisa Ficticia Prado",
}
BALANCE_CENTS = 1_800_000
DocTuple = tuple[str, str | None, str]  # doc_type, customer_id, text


class CaseMcp:
    """Returns the official context of the case (the `mcp` block of the dataset line)."""

    def __init__(self, case: AnalyzerCase) -> None:
        self._case = case

    async def get_customer_context(
        self, ctx: CallContext, req: CustomerContextRequest
    ) -> CustomerContextResponse:
        case, block = self._case, self._case.mcp
        as_of = (NOW - timedelta(seconds=block.balance_age_seconds)).isoformat()
        return CustomerContextResponse.model_validate({
            "schema_version": "1", "retrieved_at": NOW.isoformat(),
            "customer": {
                "customer_id": case.customer_id, "name": NAMES.get(case.customer_id, "Cliente"),
                "segment": "varejo", "declared_monthly_income_cents": block.income_cents,
                "income_as_of": (NOW - timedelta(seconds=60)).isoformat(),
                "income_age_seconds": 60, "journey_supported": block.journey_supported,
                "source": "eval-fake",
            },
            "contracts": [
                {"contract_id": cid, "product": "Emprestimo", "status": "DELINQUENT",
                 "balance_cents": BALANCE_CENTS, "balance_as_of": as_of,
                 "balance_age_seconds": block.balance_age_seconds, "source": "eval-fake",
                 "debts": []}
                for cid in block.contract_ids
            ],
            "conditions": {"conditions_version": block.conditions_version, "items": []},
        })


class CaseRag:
    """Returns the labelled documents of the case, with the text of the seed corpus."""

    def __init__(self, case: AnalyzerCase, docs: dict[str, DocTuple]) -> None:
        self._case = case
        self._docs = docs

    async def search(self, ctx: EventContext, customer_id: str, query: str) -> SearchResult:
        chunks: list[RetrievedChunk] = []
        for rank, doc_id in enumerate(self._case.doc_ids):
            doc_type, owner, text = self._docs[doc_id]
            chunks.append(RetrievedChunk(
                doc_id=doc_id, doc_type=_doc_type(doc_type), customer_id=owner, content=text,
                score=round(0.9 - 0.01 * rank, 4),
            ))
        return SearchResult(chunks=chunks, top_k=max(3, len(chunks)), empty=not chunks)


def _doc_type(value: str) -> DocType:
    if value == "policy":
        return "policy"
    if value == "manual":
        return "manual"
    return "attendance_history"


class EvalSessionRepository:
    """One session in memory: empty, or holding the `prior` state of the case."""

    def __init__(self, case: AnalyzerCase, session_id: UUID) -> None:
        self._case = case
        self._session_id = session_id
        self.record: SessionRecord | None = None

    def _initial(self, manager_id: str) -> SessionRecord:
        case = self._case
        if case.prior is None:
            state = empty_state(self._session_id, case.customer_id)
            return SessionRecord(self._session_id, case.customer_id, manager_id, 0, state)
        prior = case.prior
        state = ValidatedContextState(
            session_id=self._session_id, customer_id=case.customer_id, context_version=1,
            intent=(
                Intent(type=Objective(prior.intent), evidence_refs=["msg-1"])
                if prior.intent else None
            ),
            facts=[
                Fact(field=f.field, value=f.value, source="conversation", as_of=NOW, ref="msg-1",
                     confirmed=True)
                for f in prior.facts
            ],
        )
        return SessionRecord(self._session_id, case.customer_id, manager_id, 1, state)

    async def load(
        self, session_id: UUID, customer_id: str, manager_id: str, *, trace_id: str = "-"
    ) -> SessionRecord:
        if self.record is None:
            self.record = self._initial(manager_id)
        return self.record

    async def save(
        self, record: SessionRecord, new_state: ValidatedContextState, *, trace_id: str = "-"
    ) -> SessionRecord:
        version = record.context_version + 1
        stored = new_state.model_copy(update={"context_version": version})
        self.record = SessionRecord(
            record.session_id, record.customer_id, record.manager_id, version, stored
        )
        return self.record

    async def save_decision(
        self, session_id: UUID, context_version: int, decision: DecisionResponse,
        *, trace_id: str = "-",
    ) -> None:
        raise NotImplementedError


class RecordingLLM:
    """Wraps any `LLMClient`: keeps every request and response, and enforces the cost guard."""

    def __init__(self, inner: LLMClient, guard: CostGuard | None = None) -> None:
        self.provider = inner.provider
        self.model = inner.model
        self._inner = inner
        self._guard = guard
        self.requests: list[LLMRequest] = []
        self.responses: list[LLMResponse] = []

    async def complete(self, request: LLMRequest) -> LLMResponse:
        if self._guard is not None:
            self._guard.check()
        self.requests.append(request)
        response = await self._inner.complete(request)
        self.responses.append(response)
        if self._guard is not None:
            self._guard.record(response.cost_usd)
        return response
