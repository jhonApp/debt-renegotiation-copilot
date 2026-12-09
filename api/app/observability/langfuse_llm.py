"""Langfuse adapter (ADR-015): a decorator over the `LLMClient` port.

One generation is recorded per `complete()` call, with metadata only. The request and response
text is added only when the caller asks for it (`LOG_PAYLOADS=true`). The result or error of the
inner client always passes through unchanged; a backend failure is swallowed.

`LangfuseSink` imports the optional `langfuse` package: build it only through `wrap_llm`.
"""

from __future__ import annotations

import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Protocol

from app.config import Settings
from app.errors import AppError
from app.llm.client import LLMClient
from app.llm.models import LLMRequest, LLMResponse
from app.observability.events import EventContext
from app.observability.trace_context import current_trace_context, otel_trace_id

FLUSH_TIMEOUT_S = 5.0
GENERATION_NAME = "llm.complete"


@dataclass(frozen=True)
class GenerationRecord:
    """What is sent for one model call. Text fields stay None unless payloads are enabled."""

    name: str
    provider: str
    model: str
    duration_ms: int
    status: str
    trace_id: str | None = None
    session_id: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    stop_reason: str | None = None
    retries: int | None = None
    error_code: str | None = None
    input_text: str | None = None
    output_text: str | None = None


class GenerationSink(Protocol):
    def record(self, generation: GenerationRecord) -> None: ...

    def flush(self, timeout_s: float) -> None: ...


def _report_error(exc: BaseException) -> None:
    try:
        print(f"observer.export_error {type(exc).__name__}", file=sys.stderr)
    except Exception:  # noqa: BLE001
        return


class LangfuseSink:
    """The real sink, over the Langfuse SDK (the only place that knows its call names)."""

    def __init__(self, client: Any) -> None:
        self._client = client

    @classmethod
    def from_settings(cls, settings: Settings) -> LangfuseSink:
        from langfuse import Langfuse

        return cls(
            Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                base_url=settings.langfuse_host,  # `host` is deprecated in 5.x
                timeout=int(FLUSH_TIMEOUT_S),
            )
        )

    def record(self, generation: GenerationRecord) -> None:
        trace_context = (
            {"trace_id": f"{otel_trace_id(generation.trace_id):032x}"}
            if generation.trace_id
            else None
        )
        usage = {
            key: value
            for key, value in (
                ("input", generation.input_tokens), ("output", generation.output_tokens)
            )
            if value is not None
        }
        metadata: dict[str, Any] = {
            "provider": generation.provider,
            "duration_ms": generation.duration_ms,
            "stop_reason": generation.stop_reason,
            "retries": generation.retries,
            "app_trace_id": generation.trace_id,
            "session_id": generation.session_id,
            "error_code": generation.error_code,
        }
        observation = self._client.start_observation(
            trace_context=trace_context,
            name=generation.name,
            as_type="generation",
            model=generation.model,
            input=generation.input_text,
            output=generation.output_text,
            usage_details=usage or None,
            cost_details=(
                {"total": generation.cost_usd} if generation.cost_usd is not None else None
            ),
            metadata={k: v for k, v in metadata.items() if v is not None},
            level="ERROR" if generation.status == "error" else None,
            status_message=generation.error_code if generation.status == "error" else None,
        )
        observation.end()

    def flush(self, timeout_s: float) -> None:
        """Flush in a helper thread so that a slow backend never blocks longer than the bound."""
        worker = threading.Thread(target=self._client.flush, daemon=True)
        worker.start()
        worker.join(timeout_s)


class LangfuseLLMClient:
    """Implements `LLMClient` by delegating to `inner` and recording one generation per call."""

    def __init__(self, inner: LLMClient, sink: GenerationSink, *, include_text: bool) -> None:
        self._inner = inner
        self._sink = sink
        self._include_text = include_text
        self.provider = inner.provider
        self.model = inner.model

    async def complete(self, request: LLMRequest) -> LLMResponse:
        ctx = current_trace_context()
        start = time.perf_counter()
        try:
            response = await self._inner.complete(request)
        except Exception as exc:
            code = exc.code.value if isinstance(exc, AppError) else "INTERNAL"
            self._record(request, None, start, "error", code, ctx_trace=ctx)
            raise
        self._record(request, response, start, "ok", None, ctx_trace=ctx)
        return response

    def flush(self, timeout_s: float = FLUSH_TIMEOUT_S) -> None:
        try:
            self._sink.flush(timeout_s)
        except Exception as exc:  # noqa: BLE001
            _report_error(exc)

    def _record(
        self,
        request: LLMRequest,
        response: LLMResponse | None,
        start: float,
        status: str,
        error_code: str | None,
        *,
        ctx_trace: EventContext | None,
    ) -> None:
        try:
            self._sink.record(
                GenerationRecord(
                    name=GENERATION_NAME,
                    provider=self.provider,
                    model=response.model if response else self.model,
                    duration_ms=int((time.perf_counter() - start) * 1000),
                    status=status,
                    trace_id=ctx_trace.trace_id if ctx_trace else None,
                    session_id=ctx_trace.session_id if ctx_trace else None,
                    input_tokens=response.input_tokens if response else None,
                    output_tokens=response.output_tokens if response else None,
                    cost_usd=response.cost_usd if response else None,
                    stop_reason=response.stop_reason if response else None,
                    retries=response.retries if response else None,
                    error_code=error_code,
                    input_text=(
                        f"{request.system}\n\n{request.user}" if self._include_text else None
                    ),
                    output_text=response.text if (self._include_text and response) else None,
                )
            )
        except Exception as exc:  # noqa: BLE001 - a backend failure never changes the result
            _report_error(exc)
