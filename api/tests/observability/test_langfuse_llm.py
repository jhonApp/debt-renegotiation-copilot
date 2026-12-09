import pytest

from app.errors import AppError, ErrorCode
from app.llm import FakeLLMClient
from app.llm.models import LLMRequest, LLMResponse
from app.observability import EventContext, reset_trace_context, set_trace_context
from app.observability.langfuse_llm import GenerationRecord, LangfuseLLMClient

REQUEST = LLMRequest(system="SYS TEXT", user="USER TEXT", response_schema={"type": "object"})
RESPONSE = LLMResponse(
    text="OUT TEXT", input_tokens=812, output_tokens=143, model="vendor/model", retries=1,
    cost_usd=0.00032,
)


class FakeSink:
    def __init__(self) -> None:
        self.records: list[GenerationRecord] = []
        self.flushed: list[float] = []

    def record(self, generation: GenerationRecord) -> None:
        self.records.append(generation)

    def flush(self, timeout_s: float) -> None:
        self.flushed.append(timeout_s)


class FailingSink:
    def record(self, generation: GenerationRecord) -> None:
        raise RuntimeError("backend down: secret detail")

    def flush(self, timeout_s: float) -> None:
        raise RuntimeError("backend down")


async def test_one_generation_per_call_with_metadata() -> None:
    sink = FakeSink()
    client = LangfuseLLMClient(FakeLLMClient(RESPONSE), sink, include_text=False)
    assert (client.provider, client.model) == ("fake", "fake-model")
    token = set_trace_context(EventContext(trace_id="tr-1", session_id="s-1"))
    try:
        await client.complete(REQUEST)
    finally:
        reset_trace_context(token)
    (gen,) = sink.records
    assert gen.name == "llm.complete" and gen.status == "ok" and gen.error_code is None
    assert (gen.trace_id, gen.session_id) == ("tr-1", "s-1")
    assert (gen.input_tokens, gen.output_tokens, gen.cost_usd) == (812, 143, 0.00032)
    assert (gen.model, gen.stop_reason, gen.retries) == ("vendor/model", "end", 1)
    assert gen.duration_ms >= 0 and gen.input_text is None and gen.output_text is None


async def test_untraced_call_is_recorded_without_trace() -> None:
    sink = FakeSink()
    await LangfuseLLMClient(FakeLLMClient(RESPONSE), sink, include_text=False).complete(REQUEST)
    assert sink.records[0].trace_id is None


async def test_response_is_returned_unchanged() -> None:
    inner = FakeLLMClient(RESPONSE)
    client = LangfuseLLMClient(inner, FakeSink(), include_text=True)
    assert await client.complete(REQUEST) is RESPONSE
    assert inner.requests == [REQUEST]


async def test_inner_app_error_is_recorded_and_reraised() -> None:
    sink = FakeSink()
    error = AppError(ErrorCode.LLM_TIMEOUT, "timeout")
    client = LangfuseLLMClient(FakeLLMClient(error), sink, include_text=False)
    with pytest.raises(AppError) as info:
        await client.complete(REQUEST)
    assert info.value is error
    (gen,) = sink.records
    assert gen.status == "error" and gen.error_code == "LLM_TIMEOUT"
    assert gen.input_tokens is None


async def test_failing_sink_never_changes_the_result(capsys: pytest.CaptureFixture[str]) -> None:
    client = LangfuseLLMClient(FakeLLMClient(RESPONSE), FailingSink(), include_text=False)
    assert await client.complete(REQUEST) is RESPONSE
    failing = LangfuseLLMClient(
        FakeLLMClient(AppError(ErrorCode.LLM_UNAVAILABLE, "down")), FailingSink(),
        include_text=False,
    )
    with pytest.raises(AppError) as info:
        await failing.complete(REQUEST)
    assert info.value.code is ErrorCode.LLM_UNAVAILABLE
    client.flush()
    err = capsys.readouterr().err
    assert "observer.export_error RuntimeError" in err and "secret detail" not in err


def test_langfuse_sink_matches_the_installed_sdk() -> None:
    """The sink's SDK calls are valid for the installed version (tracing off: no network)."""
    import inspect

    from langfuse import Langfuse

    from app.observability.langfuse_llm import LangfuseSink

    params = inspect.signature(Langfuse.__init__).parameters
    assert "base_url" in params, "installed langfuse lacks `base_url`: the extra needs langfuse>=5"
    assert hasattr(Langfuse, "start_observation"), "installed langfuse lacks `start_observation`"
    start = inspect.signature(Langfuse.start_observation).parameters
    for name in ("trace_context", "as_type", "usage_details", "cost_details", "level", "status_message"):
        assert name in start, f"langfuse start_observation lost `{name}`: check LangfuseSink"
    sink = LangfuseSink(
        Langfuse(public_key="pk-t", secret_key="sk-t", base_url="http://localhost:9", tracing_enabled=False)
    )
    base = GenerationRecord(name="llm.complete", provider="p", model="m", duration_ms=5, status="ok")
    sink.record(base)
    sink.record(GenerationRecord(
        name="llm.complete", provider="p", model="m", duration_ms=5, status="error",
        trace_id="tr-1", session_id="s", input_tokens=1, output_tokens=2, cost_usd=0.1,
        error_code="LLM_TIMEOUT", input_text="i", output_text="o",
    ))
    sink.flush(1.0)
