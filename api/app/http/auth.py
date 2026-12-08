"""Simulated authentication and the manager-customer link check (ADR-008).

`X-Manager-Id` is a simulated identity and is never presented as real authentication. The link
check runs before anything is retrieved: no session load, MCP call, RAG search or LLM call
happens for a manager that is not linked to the customer.
"""

from __future__ import annotations

import re
import uuid
from typing import Protocol

from starlette.requests import Request

from app.contracts import MessageRequest
from app.errors import AppError, ErrorCode
from app.observability import EventContext, InMemoryRunStore, Observer, make_event

_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class LinkChecker(Protocol):
    async def is_linked(self, manager_id: str, customer_id: str) -> bool:
        """True when the pair exists in `manager_customer_links`. Raises DB_UNAVAILABLE."""
        ...


def resolve_trace_id(header: str | None, store: InMemoryRunStore) -> str:
    """The header value when it is a valid id not used by a stored run, else a new one."""
    if header is not None and _ID.match(header) and store.get_run(header) is None:
        return header
    return uuid.uuid4().hex


def trace_for(request: Request, store: InMemoryRunStore) -> str:
    """Resolve once per request and remember it for the error handlers."""
    trace_id = getattr(request.state, "trace_id", None)
    if not isinstance(trace_id, str):
        trace_id = resolve_trace_id(request.headers.get("x-trace-id"), store)
        request.state.trace_id = trace_id
    return trace_id


def require_manager(header: str | None) -> str:
    """The manager id of the request or `UNAUTHENTICATED` (missing, blank or malformed)."""
    if header is None or not header.strip() or not _ID.match(header):
        raise AppError(ErrorCode.UNAUTHENTICATED, "authentication required")
    return header


async def authorize(
    links: LinkChecker, observer: Observer, trace_id: str, manager_id: str, request: MessageRequest
) -> None:
    """Raise NOT_AUTHORIZED unless the manager is linked to the customer.

    A missing customer and a missing link give the same answer, so existence is not leaked.
    """
    ctx = EventContext(
        trace_id=trace_id, session_id=str(request.session_id), manager_id=manager_id,
        customer_id=request.customer_id,
    )
    try:
        linked = await links.is_linked(manager_id, request.customer_id)
    except AppError as exc:
        observer.emit(make_event(ctx, "authz.check", "authz", "error", error_code=exc.code.value))
        raise
    if not linked:
        observer.emit(
            make_event(
                ctx, "authz.check", "authz", "error", error_code=ErrorCode.NOT_AUTHORIZED.value,
                linked=False,
            )
        )
        raise AppError(ErrorCode.NOT_AUTHORIZED, "not authorized")
    observer.emit(make_event(ctx, "authz.check", "authz", "ok", linked=True))
