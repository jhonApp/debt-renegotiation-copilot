"""Debug routes over the in-memory run store (ADR-011), filtered by manager."""

from __future__ import annotations

import re
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.errors import AppError, ErrorCode
from app.http.auth import require_manager, trace_for
from app.http.deps import get_deps
from app.http.errors import TRACE_HEADER
from app.observability import Event, compute_metrics


def _enabled(request: Request) -> None:
    """The routes exist only while DEBUG_ROUTES_ENABLED is true; otherwise 404 NOT_FOUND."""
    deps = get_deps(request)
    trace_for(request, deps.store)
    if not deps.settings.debug_routes_enabled:
        raise AppError(ErrorCode.NOT_FOUND, "not found")


router = APIRouter(prefix="/debug", dependencies=[Depends(_enabled)])
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _owner(events: list[Event]) -> str | None:
    """The manager the run belongs to: the first event that carries one."""
    return next((e.manager_id for e in events if e.manager_id is not None), None)


def _reply(body: dict[str, Any], trace_id: str) -> JSONResponse:
    return JSONResponse(body, headers={TRACE_HEADER: trace_id})


def _not_found() -> AppError:
    return AppError(ErrorCode.NOT_FOUND, "not found")


@router.get("/runs/{run_id}")
async def get_run(run_id: str, request: Request) -> JSONResponse:
    deps = get_deps(request)
    trace_id = trace_for(request, deps.store)
    manager_id = require_manager(request.headers.get("x-manager-id"))
    events = deps.store.get_run(run_id) if _ID.match(run_id) else None
    if not events or _owner(events) != manager_id:  # unknown and foreign look the same
        raise _not_found()
    return _reply({"trace_id": run_id, "events": [e.to_dict() for e in events]}, trace_id)


@router.get("/runs")
async def list_runs(request: Request) -> JSONResponse:
    deps = get_deps(request)
    trace_id = trace_for(request, deps.store)
    manager_id = require_manager(request.headers.get("x-manager-id"))
    raw = request.query_params.get("session_id", "")
    try:
        session_id = str(uuid.UUID(raw))
    except ValueError as exc:
        raise AppError(ErrorCode.INVALID_ARGS, "invalid arguments") from exc
    runs: list[dict[str, Any]] = []
    for run_trace, events in deps.store.runs_for_session(session_id).items():
        if _owner(events) != manager_id:
            continue
        end = next((e for e in reversed(events) if e.event == "run.end"), None)
        runs.append({
            "trace_id": run_trace,
            "event_count": len(events),
            "status": end.status if end is not None else "error",
            "readiness_status": end.data.get("readiness_status") if end is not None else None,
        })
    return _reply({"session_id": session_id, "runs": runs}, trace_id)


@router.get("/metrics")
async def get_metrics(request: Request) -> JSONResponse:
    deps = get_deps(request)
    trace_id = trace_for(request, deps.store)
    require_manager(request.headers.get("x-manager-id"))
    return _reply(compute_metrics(deps.store), trace_id)
