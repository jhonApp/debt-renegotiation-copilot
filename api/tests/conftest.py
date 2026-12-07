"""Shared fixtures: settings from .env.local (integration) and a fixed clock."""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = os.environ.get("ENV_FILE", ".env.local")
FIXED_NOW = datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key] = value
    return values


@pytest.fixture(scope="session")
def env_file_values() -> dict[str, str]:
    """Values of .env.local, overridden by real environment variables of the same name."""
    path = ROOT / ENV_FILE
    if not path.exists():
        pytest.fail(f"{ENV_FILE} not found: copy .env.example and start the stack (make up)")
    values = read_env_file(path)
    values.update({k: v for k, v in os.environ.items() if k in values})
    return values


@pytest.fixture
def fixed_now() -> datetime:
    return FIXED_NOW


# psycopg async cannot run on the Windows ProactorEventLoop (the Linux CI is unaffected).
if sys.platform == "win32":
    import asyncio
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@pytest.fixture
async def db_conn(env_file_values: dict[str, str]):  # type: ignore[no-untyped-def]
    """A direct autocommit connection (role app_rw) to inspect and clean `knowledge_chunks`."""
    import psycopg

    async with await psycopg.AsyncConnection.connect(
        env_file_values["DATABASE_URL"], autocommit=True
    ) as conn:
        yield conn


@pytest.fixture
def corpus_dir():  # type: ignore[no-untyped-def]
    """A private temporary folder (the shared pytest temp root is not writable on every machine)."""
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory(prefix="rag-corpus-") as name:
        yield Path(name)
