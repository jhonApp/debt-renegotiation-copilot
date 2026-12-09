"""Factories for the optional adapters (ADR-015). Flags off: the input is returned unchanged.

The optional packages are imported lazily, so a default install never loads them.
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Callable
from types import ModuleType

from app.config import Settings
from app.errors import ConfigError
from app.llm.client import LLMClient
from app.observability.observer import CompositeObserver, Observer

INSTALL_HINT = "uv sync --extra observability"


def require_package(module: str) -> ModuleType:
    """Import an optional package or raise ConfigError with the install hint."""
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise ConfigError(
            f"package {module!r} is not installed; run: {INSTALL_HINT}"
        ) from exc


def shutdown_adapters(observer: Observer, client: LLMClient, timeout_s: float = 5.0) -> None:
    """Flush and close whatever adapters `build_observer` and `wrap_llm` put in place.

    Never raises. Each step is bounded by `timeout_s`: a slow backend delays the shutdown by at
    most that long (the work continues in a daemon thread).
    """
    members = observer.members if isinstance(observer, CompositeObserver) else (observer,)
    steps: list[Callable[[], object]] = []
    for member in members:
        close = getattr(member, "shutdown", None)
        if callable(close):
            steps.append(close)
    flush = getattr(client, "flush", None)
    if callable(flush):
        steps.append(lambda: flush(timeout_s))
    for step in steps:
        worker = threading.Thread(target=_quietly, args=(step,), daemon=True)
        worker.start()
        worker.join(timeout_s)


def _quietly(step: Callable[[], object]) -> None:
    try:
        step()
    except Exception:  # noqa: BLE001 - shutting down never raises
        return


def build_observer(settings: Settings, base: Observer) -> Observer:
    """Return `base`, composed with the OpenTelemetry observer when OTEL_ENABLED is true."""
    if not settings.otel_enabled:
        return base
    require_package("opentelemetry.sdk.trace")
    require_package("opentelemetry.exporter.otlp.proto.http.trace_exporter")
    from app.observability.otel import OtelObserver

    return CompositeObserver(base, OtelObserver.from_settings(settings))


def wrap_llm(settings: Settings, client: LLMClient) -> LLMClient:
    """Return `client`, wrapped by the Langfuse decorator when LANGFUSE_ENABLED is true."""
    if not settings.langfuse_enabled:
        return client
    require_package("langfuse")
    from app.observability.langfuse_llm import LangfuseLLMClient, LangfuseSink

    return LangfuseLLMClient(
        client, LangfuseSink.from_settings(settings), include_text=settings.log_payloads
    )
