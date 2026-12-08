"""`/healthz`: database reachability plus the LLM and knowledge status (spec Section 5)."""

from __future__ import annotations

import asyncio
import socket
from urllib.parse import urlparse

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.http.deps import get_deps

router = APIRouter()
VERSION = "0.0.0"


def db_reachable(database_url: str) -> bool:
    parsed = urlparse(database_url)
    if not parsed.hostname:
        return False
    try:
        with socket.create_connection((parsed.hostname, parsed.port or 5432), timeout=2):
            return True
    except OSError:
        return False


@router.get("/healthz", response_model=None)
async def healthz(request: Request) -> JSONResponse:
    deps = get_deps(request)
    if not await asyncio.to_thread(db_reachable, deps.settings.database_url):
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "service": "api", "error_code": "DB_UNAVAILABLE"},
        )
    knowledge = deps.bootstrap.status if deps.bootstrap is not None else "ready"
    return JSONResponse({
        "status": "ok", "service": "api", "version": VERSION,
        "llm_configured": deps.llm_configured, "knowledge": knowledge,
    })
