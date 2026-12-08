"""`LinkChecker` over `manager_customer_links` (role `app_rw` has SELECT, 005_roles.sql)."""

from __future__ import annotations

import asyncio
from types import TracebackType
from typing import Self

import psycopg
from psycopg_pool import AsyncConnectionPool

from app.errors import AppError, ErrorCode

_SELECT = "SELECT 1 FROM manager_customer_links WHERE manager_id = %s AND customer_id = %s"


class PostgresLinkChecker:
    def __init__(self, database_url: str, timeout_s: float = 5.0) -> None:
        self._timeout_s = timeout_s
        self._pool = AsyncConnectionPool(
            database_url, min_size=1, max_size=3, open=False, timeout=timeout_s
        )

    async def open(self) -> None:
        try:
            await self._pool.open(wait=True, timeout=self._timeout_s)
        except Exception as exc:  # the pool reports its own timeout type
            raise _unavailable() from exc

    async def close(self) -> None:
        await self._pool.close()

    async def __aenter__(self) -> Self:
        await self.open()
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def is_linked(self, manager_id: str, customer_id: str) -> bool:
        try:
            async with asyncio.timeout(self._timeout_s), self._pool.connection() as conn:
                cur = await conn.execute(_SELECT, (manager_id, customer_id))
                return await cur.fetchone() is not None
        except (psycopg.Error, TimeoutError, OSError) as exc:
            raise _unavailable() from exc
        except Exception as exc:  # pool errors (PoolTimeout) are not psycopg.Error
            if type(exc).__module__.startswith("psycopg_pool"):
                raise _unavailable() from exc
            raise


def _unavailable() -> AppError:
    return AppError(ErrorCode.DB_UNAVAILABLE, "database unavailable")
