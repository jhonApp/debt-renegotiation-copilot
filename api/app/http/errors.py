"""One error body for the whole API: `{error_code, message, trace_id}` with fixed messages.

The messages are constant English texts: no value, cause or stack trace can reach a client (T5).
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors import AppError, ErrorCode

TRACE_HEADER = "X-Trace-Id"

STATUS: dict[ErrorCode, int] = {
    ErrorCode.INVALID_ARGS: 400,
    ErrorCode.UNAUTHENTICATED: 401,
    ErrorCode.NOT_AUTHORIZED: 403,
    ErrorCode.SESSION_CUSTOMER_MISMATCH: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.SESSION_CONFLICT: 409,
    ErrorCode.INTERNAL: 500,
    ErrorCode.DB_UNAVAILABLE: 503,
}
MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.INVALID_ARGS: "invalid arguments",
    ErrorCode.UNAUTHENTICATED: "authentication required",
    ErrorCode.NOT_AUTHORIZED: "not authorized",
    ErrorCode.SESSION_CUSTOMER_MISMATCH: "not authorized",
    ErrorCode.NOT_FOUND: "not found",
    ErrorCode.SESSION_CONFLICT: "session was changed by another request",
    ErrorCode.INTERNAL: "internal error",
    ErrorCode.DB_UNAVAILABLE: "database unavailable",
}


def trace_of(request: Request) -> str:
    """The trace id of this request (set by `trace_for`), or a fresh one before it was resolved."""
    trace_id = getattr(request.state, "trace_id", None)
    if not isinstance(trace_id, str):
        trace_id = uuid.uuid4().hex
        request.state.trace_id = trace_id
    return trace_id


def public_code(code: ErrorCode) -> ErrorCode:
    """Codes without an HTTP mapping are reported as INTERNAL."""
    return code if code in STATUS else ErrorCode.INTERNAL


def error_response(code: ErrorCode, trace_id: str) -> JSONResponse:
    code = public_code(code)
    body: dict[str, Any] = {
        "error_code": code.value, "message": MESSAGES[code], "trace_id": trace_id,
    }
    return JSONResponse(body, status_code=STATUS[code], headers={TRACE_HEADER: trace_id})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.code, trace_of(request))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(ErrorCode.INVALID_ARGS, trace_of(request))

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = ErrorCode.NOT_FOUND if exc.status_code == 404 else ErrorCode.INVALID_ARGS
        response = error_response(code, trace_of(request))
        response.status_code = exc.status_code
        return response

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        return error_response(ErrorCode.INTERNAL, trace_of(request))
