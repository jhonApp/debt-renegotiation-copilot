"""Session persistence with an optimistic lock on `context_version` (ADR-003).

Raw parameterized SQL over psycopg 3 async, through the `app_rw` role. The table has no DELETE
grant, and a conflict is never retried: the last valid state stays and the caller decides.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Protocol, Self
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool
from pydantic import ValidationError

from app.contracts.decision import DecisionResponse
from app.contracts.state import ValidatedContextState, empty_state
from app.errors import AppError, ErrorCode, SessionConflictError, SessionCustomerMismatch
from app.observability import EventContext, NullObserver, Observer, make_event

_SELECT = (
    "SELECT customer_id, manager_id, context_version, state, decision "
    "FROM sessions WHERE session_id = %s"
)
_INSERT = (
    "INSERT INTO sessions (session_id, customer_id, manager_id, context_version, state) "
    "VALUES (%s, %s, %s, 1, %s) ON CONFLICT (session_id) DO NOTHING"
)
_UPDATE = (
    "UPDATE sessions SET state = %s, context_version = context_version + 1, updated_at = now() "
    "WHERE session_id = %s AND context_version = %s AND customer_id = %s"
)
_SAVE_DECISION = (
    "UPDATE sessions SET decision = %s, updated_at = now() "
    "WHERE session_id = %s AND context_version = %s"
)


@dataclass(frozen=True)
class SessionRecord:
    """A session as stored. `context_version` 0 means it has never been saved."""

    session_id: UUID
    customer_id: str
    manager_id: str
    context_version: int
    state: ValidatedContextState
    decision: DecisionResponse | None = None


class SessionRepository(Protocol):
    async def load(
        self, session_id: UUID, customer_id: str, manager_id: str, *, trace_id: str = "-"
    ) -> SessionRecord: ...

    async def save(
        self, record: SessionRecord, new_state: ValidatedContextState, *, trace_id: str = "-"
    ) -> SessionRecord: ...

    async def save_decision(
        self,
        session_id: UUID,
        context_version: int,
        decision: DecisionResponse,
        *,
        trace_id: str = "-",
    ) -> None: ...


def _internal() -> AppError:
    return AppError(ErrorCode.INTERNAL, "internal error")


class PostgresSessionRepository:
    def __init__(
        self, database_url: str, timeout_s: float = 5.0, observer: Observer | None = None
    ) -> None:
        self._timeout_s = timeout_s
        self._observer: Observer = observer if observer is not None else NullObserver()
        self._pool = AsyncConnectionPool(
            database_url, min_size=1, max_size=5, open=False, timeout=timeout_s
        )

    async def open(self) -> None:
        await self._pool.open(wait=True, timeout=self._timeout_s)

    async def close(self) -> None:
        await self._pool.close()

    async def __aenter__(self) -> Self:
        await self.open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    # ------------------------------------------------------------------ operations

    async def load(
        self, session_id: UUID, customer_id: str, manager_id: str, *, trace_id: str = "-"
    ) -> SessionRecord:
        ctx = EventContext(
            trace_id=trace_id, session_id=str(session_id), manager_id=manager_id,
            customer_id=customer_id,
        )
        start = time.perf_counter()
        try:
            row = await self._fetch_one(_SELECT, (session_id,))
            if row is None:
                self._emit(ctx, "session.load", "ok", start, found=False, version=0)
                return SessionRecord(
                    session_id, customer_id, manager_id, 0, empty_state(session_id, customer_id)
                )
            row_customer, row_manager, version, state, decision = row
            if row_customer != customer_id:
                raise SessionCustomerMismatch
            record = SessionRecord(
                session_id=session_id,
                customer_id=row_customer,
                manager_id=row_manager,
                context_version=version,
                state=ValidatedContextState.model_validate(state),
                decision=DecisionResponse.model_validate(decision) if decision else None,
            )
        except AppError as exc:
            self._emit(ctx, "session.load", "error", start, exc.code.value, found=None)
            raise
        except ValidationError as exc:  # stored data no longer matches the contract
            self._emit(ctx, "session.load", "error", start, ErrorCode.CONTRACT_VIOLATION.value)
            raise AppError(
                ErrorCode.CONTRACT_VIOLATION, "stored session does not match the contract"
            ) from exc
        self._emit(ctx, "session.load", "ok", start, found=True, version=record.context_version)
        return record

    async def save(
        self, record: SessionRecord, new_state: ValidatedContextState, *, trace_id: str = "-"
    ) -> SessionRecord:
        before = record.context_version
        ctx = EventContext(
            trace_id=trace_id, session_id=str(record.session_id), context_version=before,
            manager_id=record.manager_id, customer_id=record.customer_id,
        )
        start = time.perf_counter()
        after = before + 1
        stored = new_state.model_copy(update={"context_version": after})
        payload = Jsonb(stored.model_dump(mode="json"))
        try:
            if before == 0:
                params: tuple[Any, ...] = (
                    record.session_id, record.customer_id, record.manager_id, payload,
                )
                changed = await self._execute(_INSERT, params)
            else:
                params = (payload, record.session_id, before, record.customer_id)
                changed = await self._execute(_UPDATE, params)
            if changed == 0:
                raise SessionConflictError
        except SessionConflictError:
            self._emit(
                ctx, "session.save", "error", start, ErrorCode.SESSION_CONFLICT.value,
                conflict=True, version_before=before,
            )
            raise
        except AppError as exc:
            self._emit(ctx, "session.save", "error", start, exc.code.value, conflict=False)
            raise
        self._emit(
            ctx, "session.save", "ok", start, conflict=False, version_before=before,
            version_after=after,
        )
        return SessionRecord(
            session_id=record.session_id,
            customer_id=record.customer_id,
            manager_id=record.manager_id,
            context_version=after,
            state=stored,
            decision=record.decision,
        )

    async def save_decision(
        self,
        session_id: UUID,
        context_version: int,
        decision: DecisionResponse,
        *,
        trace_id: str = "-",
    ) -> None:
        ctx = EventContext(
            trace_id=trace_id, session_id=str(session_id), context_version=context_version
        )
        start = time.perf_counter()
        try:
            changed = await self._execute(
                _SAVE_DECISION,
                (Jsonb(decision.model_dump(mode="json")), session_id, context_version),
            )
            if changed == 0:
                raise SessionConflictError
        except SessionConflictError:
            self._emit(
                ctx, "persist.decision", "error", start, ErrorCode.SESSION_CONFLICT.value,
                conflict=True,
            )
            raise
        except AppError as exc:
            self._emit(ctx, "persist.decision", "error", start, exc.code.value)
            raise
        self._emit(ctx, "persist.decision", "ok", start)

    # ------------------------------------------------------------------ plumbing

    def _emit(
        self,
        ctx: EventContext,
        event: str,
        status: str,
        start: float,
        error_code: str | None = None,
        **data: Any,
    ) -> None:
        self._observer.emit(
            make_event(
                ctx, event, event.split(".")[0], status,
                duration_ms=int((time.perf_counter() - start) * 1000), error_code=error_code,
                **data,
            )
        )

    async def _fetch_one(self, sql: str, params: tuple[Any, ...]) -> tuple[Any, ...] | None:
        try:
            async with asyncio.timeout(self._timeout_s), self._pool.connection() as conn:
                cur = await conn.execute(sql, params)
                row: tuple[Any, ...] | None = await cur.fetchone()
                return row
        except (psycopg.Error, TimeoutError, OSError) as exc:
            raise _internal() from exc

    async def _execute(self, sql: str, params: tuple[Any, ...]) -> int:
        try:
            async with asyncio.timeout(self._timeout_s), self._pool.connection() as conn:
                cur = await conn.execute(sql, params)
                return cur.rowcount
        except (psycopg.Error, TimeoutError, OSError) as exc:
            raise _internal() from exc
