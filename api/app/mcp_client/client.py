"""The single MCP client: allowlist, validation, id injection, timeout, bounded retries.

Retries cover transport failures and timeouts only. A domain error (`isError`) is deterministic
and never retried; the tools are idempotent, so a retry after a timeout is safe (guidelines
rule 7).
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from app.contracts.mcp_tools import (
    CustomerContextRequest,
    CustomerContextResponse,
    ReadinessRequest,
    ReadinessResult,
    SimulationRequest,
    SimulationResult,
    ToolErrorBody,
)
from app.errors import (
    AppError,
    ErrorCode,
    contract_violation_from,
    invalid_args_from,
)
from app.mcp_client.allowlist import (
    GET_CUSTOMER_CONTEXT,
    SIMULATE_RENEGOTIATION,
    VALIDATE_DECISION_READINESS,
    Role,
    ToolAllowlist,
)
from app.observability import EventContext, NullObserver, Observer, make_event, note_step

_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_Resp = TypeVar("_Resp", bound=BaseModel)
_Req = TypeVar("_Req", bound=BaseModel)


@dataclass(frozen=True)
class CallContext:
    """Who is calling and for which run. The client sends these three ids to Go on every call."""

    trace_id: str
    session_id: str
    manager_id: str
    role: Role


@dataclass(frozen=True)
class RawToolResult:
    is_error: bool
    text: str


class TransportTimeout(Exception):
    """The call did not finish within the timeout."""


class TransportUnavailable(Exception):
    """The server could not be reached (connection refused, reset, protocol failure)."""


class ToolTransport(Protocol):
    async def call(self, tool: str, arguments: dict[str, Any], timeout_s: float) -> RawToolResult:
        ...


class SdkTransport:
    """Streamable HTTP through the official `mcp` SDK. The Go server is stateless, so each call
    opens its own short session (initialize, call, close)."""

    def __init__(self, endpoint: str) -> None:
        self._endpoint = endpoint

    async def call(self, tool: str, arguments: dict[str, Any], timeout_s: float) -> RawToolResult:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        try:
            async with asyncio.timeout(timeout_s):
                async with streamable_http_client(self._endpoint) as streams:
                    async with ClientSession(streams[0], streams[1]) as session:
                        await session.initialize()
                        result = await session.call_tool(tool, arguments)
        except TimeoutError as exc:
            raise TransportTimeout from exc
        except BaseExceptionGroup as group:
            if any(isinstance(e, TimeoutError) for e in group.exceptions):
                raise TransportTimeout from group
            raise TransportUnavailable from group
        except Exception as exc:
            raise TransportUnavailable from exc
        text = "".join(getattr(block, "text", "") for block in result.content)
        return RawToolResult(is_error=bool(result.is_error), text=text)


def _as_code(value: str) -> ErrorCode:
    try:
        return ErrorCode(value)
    except ValueError:
        return ErrorCode.INTERNAL


class McpClient:
    def __init__(
        self,
        transport: ToolTransport,
        *,
        timeout_s: float = 10.0,
        max_retries: int = 2,
        allowlist: ToolAllowlist | None = None,
        observer: Observer | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        backoff_s: float = 0.2,
    ) -> None:
        self._transport = transport
        self._timeout_s = timeout_s
        self._max_retries = max_retries
        self._allowlist = allowlist or ToolAllowlist()
        self._observer: Observer = observer if observer is not None else NullObserver()
        self._sleep = sleep
        self._backoff_s = backoff_s

    # ------------------------------------------------------------------ the three tools

    async def get_customer_context(
        self, ctx: CallContext, req: CustomerContextRequest
    ) -> CustomerContextResponse:
        return await self._call(ctx, GET_CUSTOMER_CONTEXT, req, CustomerContextResponse)

    async def validate_decision_readiness(
        self, ctx: CallContext, req: ReadinessRequest
    ) -> ReadinessResult:
        return await self._call(ctx, VALIDATE_DECISION_READINESS, req, ReadinessResult)

    async def simulate_renegotiation(
        self, ctx: CallContext, req: SimulationRequest
    ) -> SimulationResult:
        return await self._call(ctx, SIMULATE_RENEGOTIATION, req, SimulationResult)

    # ------------------------------------------------------------------ the one call path

    async def _call(
        self, ctx: CallContext, tool: str, req: _Req, response_model: type[_Resp]
    ) -> _Resp:
        result: _Resp | None = None
        try:
            result = await self._attempt(ctx, tool, req, response_model)
            return result
        finally:
            note_step(f"mcp.{tool}", req, result)  # step-level tracing: payloads only

    async def _attempt(
        self, ctx: CallContext, tool: str, req: _Req, response_model: type[_Resp]
    ) -> _Resp:
        start = time.perf_counter()
        customer_id = getattr(req, "customer_id", None)
        version = getattr(req, "context_version", None)
        event_ctx = EventContext(
            trace_id=ctx.trace_id, session_id=ctx.session_id, context_version=version,
            manager_id=ctx.manager_id, customer_id=customer_id if isinstance(customer_id, str)
            else None,
        )

        def emit(status: str, error_code: str | None = None, **data: Any) -> None:
            self._observer.emit(
                make_event(
                    event_ctx, "mcp.call", "mcp", status,
                    duration_ms=int((time.perf_counter() - start) * 1000),
                    error_code=error_code, tool=tool, **data,
                )
            )

        try:
            arguments = self._prepare(ctx, tool, req)
        except AppError as exc:
            emit("error", exc.code.value, retries=0)
            raise

        attempt = 0
        while True:
            try:
                raw = await self._transport.call(tool, arguments, self._timeout_s)
                break
            except (TransportTimeout, TransportUnavailable) as exc:
                code = (
                    ErrorCode.MCP_TIMEOUT if isinstance(exc, TransportTimeout)
                    else ErrorCode.MCP_UNAVAILABLE
                )
                if attempt >= self._max_retries:
                    emit("error", code.value, retries=attempt)
                    raise AppError(
                        code, "MCP server did not answer in time"
                        if code is ErrorCode.MCP_TIMEOUT else "MCP server is unavailable",
                        ctx.trace_id,
                    ) from exc
                emit("retry", code.value, retries=attempt)
                attempt += 1
                await self._sleep(self._backoff_s * attempt)

        if raw.is_error:
            error = self._map_error(ctx, raw.text)
            emit("error", error.code.value, retries=attempt)
            raise error
        try:
            result = response_model.model_validate(json.loads(raw.text))
        except (ValidationError, ValueError) as exc:
            emit("error", ErrorCode.CONTRACT_VIOLATION.value, retries=attempt)
            if isinstance(exc, ValidationError):
                raise contract_violation_from(exc, ctx.trace_id) from exc
            raise AppError(
                ErrorCode.CONTRACT_VIOLATION, "response is not valid JSON", ctx.trace_id
            ) from exc
        emit("ok", retries=attempt)
        return result

    def _prepare(self, ctx: CallContext, tool: str, req: BaseModel) -> dict[str, Any]:
        """Allowlist first (no I/O), then validation, then id injection."""
        self._allowlist.check(ctx.role, tool)
        for name, value in (
            ("trace_id", ctx.trace_id), ("session_id", ctx.session_id),
            ("manager_id", ctx.manager_id),
        ):
            if not _ID.match(value):
                raise AppError(ErrorCode.INVALID_ARGS, f"invalid arguments: {name}")
        try:
            # Re-validate: a model built with model_construct must not reach the network.
            checked = type(req).model_validate(req.model_dump())
        except ValidationError as exc:
            raise invalid_args_from(exc) from exc
        arguments = checked.model_dump(mode="json", exclude_none=True)
        arguments.update(
            {"manager_id": ctx.manager_id, "session_id": ctx.session_id, "trace_id": ctx.trace_id}
        )
        return arguments

    @staticmethod
    def _map_error(ctx: CallContext, text: str) -> AppError:
        try:
            body = ToolErrorBody.model_validate(json.loads(text))
        except (ValidationError, ValueError):
            return AppError(
                ErrorCode.CONTRACT_VIOLATION, "error body does not match the contract", ctx.trace_id
            )
        return AppError(_as_code(body.error_code), body.message, body.trace_id or ctx.trace_id)
