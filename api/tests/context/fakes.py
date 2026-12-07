"""Fake MCP client, fake RAG and an in-memory session repository for the worker tests."""

from __future__ import annotations

from uuid import UUID

from app.contracts import (
    CustomerContextRequest,
    CustomerContextResponse,
    DecisionResponse,
    ValidatedContextState,
    empty_state,
)
from app.errors import AppError, SessionConflictError, SessionCustomerMismatch
from app.mcp_client import CallContext
from app.observability import EventContext
from app.rag.models import SearchResult
from app.session import SessionRecord


class FakeMcp:
    def __init__(self, response: CustomerContextResponse | AppError) -> None:
        self.response = response
        self.calls: list[tuple[CallContext, CustomerContextRequest]] = []

    async def get_customer_context(
        self, ctx: CallContext, req: CustomerContextRequest
    ) -> CustomerContextResponse:
        self.calls.append((ctx, req))
        if isinstance(self.response, AppError):
            raise self.response
        return self.response


class FakeRag:
    def __init__(self, result: SearchResult | AppError) -> None:
        self.result = result
        self.queries: list[tuple[str, str]] = []

    async def search(self, ctx: EventContext, customer_id: str, query: str) -> SearchResult:
        self.queries.append((customer_id, query))
        if isinstance(self.result, AppError):
            raise self.result
        return self.result


class InMemoryRepository:
    """Implements the part of `SessionRepository` the worker uses, with a scripted conflict."""

    def __init__(self, record: SessionRecord | None = None, *, conflict: bool = False) -> None:
        self.record = record
        self.conflict = conflict
        self.loads: list[tuple[UUID, str, str]] = []
        self.saves: list[tuple[SessionRecord, ValidatedContextState]] = []

    async def load(
        self, session_id: UUID, customer_id: str, manager_id: str, *, trace_id: str = "-"
    ) -> SessionRecord:
        self.loads.append((session_id, customer_id, manager_id))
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
