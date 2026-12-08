"""Factories for the optional adapters (ADR-015). Flags off: the input is returned unchanged.

The optional packages are imported lazily, so a default install never loads them.
"""

from __future__ import annotations

import importlib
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
