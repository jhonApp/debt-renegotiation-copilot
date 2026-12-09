"""App factory: routes, CORS, error handlers and the lifespan that opens and closes the pools."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import Settings, load_settings
from app.http import debug, health, routes
from app.http.deps import Deps
from app.http.errors import TRACE_HEADER, install_error_handlers

SHUTDOWN_TIMEOUT_S = 5.0


class _LazyCors:
    """CORS built on the first request, from the settings of the app (known after startup)."""

    def __init__(self, app: ASGIApp, settings: Callable[[], Settings]) -> None:
        self._app = app
        self._settings = settings
        self._inner: ASGIApp | None = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":  # lifespan runs before the settings exist
            await self._app(scope, receive, send)
            return
        if self._inner is None:
            self._inner = CORSMiddleware(
                self._app,
                allow_origins=list(self._settings().cors_allow_origins),
                allow_methods=["GET", "POST", "OPTIONS"],
                allow_headers=["Content-Type", "X-Manager-Id", "X-Trace-Id"],
                expose_headers=[TRACE_HEADER],
                allow_credentials=False,
            )
        await self._inner(scope, receive, send)


def create_app(deps: Deps | None = None) -> FastAPI:
    """`deps` None builds the real ones from the environment when the app starts."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if deps is None:
            from app.composition import build_deps

            app.state.deps = build_deps(load_settings())
        current: Deps = app.state.deps
        opened: list[Any] = []
        task: asyncio.Task[None] | None = None
        try:
            for item in current.lifecycle:
                await item.open()
                opened.append(item)
            if current.bootstrap is not None:
                task = asyncio.create_task(current.bootstrap.run())
            yield
        finally:
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
            for item in reversed(opened):
                with contextlib.suppress(Exception):
                    await item.close()
            for hook in current.shutdown:  # RF-10: flush the optional adapters, bounded
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(asyncio.to_thread(hook), SHUTDOWN_TIMEOUT_S + 1)

    app = FastAPI(title="debt-renegotiation-copilot api", version=health.VERSION, lifespan=lifespan)
    if deps is not None:
        app.state.deps = deps
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(routes.router)
    app.include_router(debug.router)  # answers 404 itself when DEBUG_ROUTES_ENABLED is false
    app.add_middleware(_LazyCors, settings=lambda: app.state.deps.settings)
    return app
