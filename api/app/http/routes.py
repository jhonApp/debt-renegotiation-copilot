"""`POST /messages`: the check order of spec Section 1, no step runs before the previous passed."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.contracts import MessageRequest
from app.errors import AppError, ErrorCode
from app.http.auth import authorize, require_manager, trace_for
from app.http.deps import get_deps
from app.http.errors import TRACE_HEADER

MAX_BODY_BYTES = 64 * 1024
router = APIRouter()


def _invalid() -> AppError:
    return AppError(ErrorCode.INVALID_ARGS, "invalid arguments")


async def read_body(request: Request) -> bytes:
    """The body, refusing more than 64 KiB without reading past the limit (T12)."""
    declared = request.headers.get("content-length")
    if declared is not None and (not declared.isdigit() or int(declared) > MAX_BODY_BYTES):
        raise _invalid()
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BODY_BYTES:
            raise _invalid()
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/messages")
async def post_message(request: Request) -> JSONResponse:
    deps = get_deps(request)
    trace_id = trace_for(request, deps.store)  # 1. trace id
    manager_id = require_manager(request.headers.get("x-manager-id"))  # 2. authentication
    body = await read_body(request)  # 3. body
    try:
        message = MessageRequest.model_validate_json(body)
    except ValidationError as exc:
        raise _invalid() from exc
    await authorize(deps.links, deps.observer, trace_id, manager_id, message)  # 4. link check
    try:
        response = await deps.runner.run(manager_id, trace_id, message)  # 5. graph run
    except AppError:
        raise
    except Exception as exc:  # never leak the cause: the handler answers a fixed 500
        raise AppError(ErrorCode.INTERNAL, "internal error") from exc
    return JSONResponse(response.model_dump(mode="json"), headers={TRACE_HEADER: trace_id})
