"""Fake MCP client, fake RAG and an in-memory session repository for the worker tests."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.config import load_settings
from app.context import ContextWorker
from app.contracts import (
    CustomerContextRequest,
    CustomerContextResponse,
    DecisionResponse,
    MessageRequest,
    ValidatedContextState,
    empty_state,
)
from app.errors import AppError, SessionConflictError, SessionCustomerMismatch
from app.llm import FakeLLMClient
from app.mcp_client import CallContext, Role
from app.observability import EventContext, InMemoryRunStore, Observer
from app.rag.models import SearchResult
from app.session import SessionRecord
from tests.context.states import NOW, SESSION_ID, customer_context, make_record, search_result


class FakeMcp:
    def __init__(
        self, response: CustomerContextResponse | AppError, log: list[str] | None = None
    ) -> None:
        self.response = response
        self.log = log if log is not None else []
        self.calls: list[tuple[CallContext, CustomerContextRequest]] = []

    async def get_customer_context(
        self, ctx: CallContext, req: CustomerContextRequest
    ) -> CustomerContextResponse:
        self.calls.append((ctx, req))
        self.log.append("mcp")
        if isinstance(self.response, AppError):
            raise self.response
        return self.response


class FakeRag:
    def __init__(self, result: SearchResult | AppError, log: list[str] | None = None) -> None:
        self.result = result
        self.log = log if log is not None else []
        self.queries: list[tuple[str, str]] = []

    async def search(self, ctx: EventContext, customer_id: str, query: str) -> SearchResult:
        self.queries.append((customer_id, query))
        self.log.append("rag")
        if isinstance(self.result, AppError):
            raise self.result
        return self.result


class InMemoryRepository:
    """Implements the part of `SessionRepository` the worker uses, with a scripted conflict."""

    def __init__(
        self, record: SessionRecord | None = None, *, conflict: bool = False,
        log: list[str] | None = None,
    ) -> None:
        self.record = record
        self.log = log if log is not None else []
        self.conflict = conflict
        self.loads: list[tuple[UUID, str, str]] = []
        self.saves: list[tuple[SessionRecord, ValidatedContextState]] = []

    async def load(
        self, session_id: UUID, customer_id: str, manager_id: str, *, trace_id: str = "-"
    ) -> SessionRecord:
        self.loads.append((session_id, customer_id, manager_id))
        self.log.append("load")
        if self.record is None:
            return SessionRecord(
                session_id, customer_id, manager_id, 0, empty_state(session_id, customer_id)
            )
        if self.record.customer_id != customer_id:
            raise SessionCustomerMismatch
        return self.record

    async def save(
        self, record: SessionRecord, new_state: ValidatedContextState, *, trace_id: str = "-"
    ) -> SessionRecord:
        self.saves.append((record, new_state))
        self.log.append("save")
        if self.conflict:
            raise SessionConflictError
        stored = new_state.model_copy(update={"context_version": record.context_version + 1})
        self.record = SessionRecord(
            record.session_id, record.customer_id, record.manager_id,
            record.context_version + 1, stored,
        )
        return self.record

    async def save_decision(
        self, session_id: UUID, context_version: int, decision: DecisionResponse,
        *, trace_id: str = "-",
    ) -> None:
        raise NotImplementedError


class LoggingLLM(FakeLLMClient):
    """A fake model that also writes to the shared call log."""

    def __init__(self, *script: Any, log: list[str], **kwargs: Any) -> None:
        super().__init__(*script, **kwargs)
        self.log = log

    async def complete(self, request):  # type: ignore[no-untyped-def]
        self.log.append("llm")
        return await super().complete(request)


MESSAGE = "Quero diminuir a parcela, consigo pagar 1200 por mes"
DB = "postgresql://app_rw:pw@localhost:5432/db"


def call_ctx(manager: str = "mgr-001", trace: str = "tr-1", role: Role = Role.CONTEXT) -> CallContext:
    return CallContext(trace_id=trace, session_id=str(SESSION_ID), manager_id=manager, role=role)


def message_request(message: str = MESSAGE, customer: str = "cus-001") -> MessageRequest:
    return MessageRequest(session_id=SESSION_ID, customer_id=customer, message=message)


class Rig:
    """A worker wired to fakes, with the objects the tests inspect."""

    def __init__(
        self,
        llm: FakeLLMClient | None = None,
        *,
        mcp: FakeMcp | None = None,
        rag: FakeRag | None = None,
        repo: InMemoryRepository | None = None,
        observer: Observer | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        self.log: list[str] = []
        self.store = InMemoryRunStore()
        self.mcp = mcp or FakeMcp(customer_context(), self.log)
        self.rag = rag or FakeRag(search_result(), self.log)
        self.repo = repo or InMemoryRepository(make_record(), log=self.log)
        self.llm = llm or LoggingLLM("{}", log=self.log)
        self.worker = ContextWorker(
            self.repo, self.mcp, self.rag, self.llm,
            load_settings({"DATABASE_URL": DB, **(env or {})}),
            observer if observer is not None else self.store, clock=lambda: NOW,
        )

    async def run(self, message: str = MESSAGE, customer: str = "cus-001") -> SessionRecord:
        return await self.worker.run(call_ctx(), message_request(message, customer))
