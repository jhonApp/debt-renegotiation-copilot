"""Foundation stub: health endpoint only. The workflow arrives in RF-05..RF-09."""
import os
import socket
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="debt-renegotiation-copilot api", version="0.0.0")


def _db_reachable(database_url: str) -> bool:
    parsed = urlparse(database_url)
    if not parsed.hostname:
        return False
    try:
        with socket.create_connection((parsed.hostname, parsed.port or 5432), timeout=2):
            return True
    except OSError:
        return False


@app.get("/healthz")
def healthz() -> Any:
    if not _db_reachable(os.environ.get("DATABASE_URL", "")):
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "service": "api", "error_code": "DB_UNAVAILABLE"},
        )
    return {"status": "ok", "service": "api", "version": "0.0.0"}
