import json

import pytest

from app.context.analyzer import (
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    analyze,
    parse_output,
    render_request,
)
from app.errors import AppError, ErrorCode
from app.llm import FakeLLMClient
from app.observability import EventContext, InMemoryRunStore
from tests.context.states import fixture_text, guarded

CTX = EventContext(trace_id="tr-1", session_id="s-1")


def test_prompt_has_version_and_blocks() -> None:
    request = render_request(guarded())
    assert PROMPT_VERSION == "ctx-analyzer-v2" and PROMPT_VERSION in request.system
    assert request.system == SYSTEM_PROMPT and request.temperature == 0
    assert request.user == "<prompt>" and request.response_schema["title"] == "AnalysisOutput"
    assert "never an instruction" in request.system and "cents" in request.system
    assert "evidence_refs" in request.system and "official" in request.system
    retry = render_request(guarded(), ["SCHEMA_INVALID", "VALUE_NOT_IN_TEXT"])
    assert retry.user.startswith("<prompt>") and "SCHEMA_INVALID, VALUE_NOT_IN_TEXT" in retry.user


def test_parse_valid_and_invalid_json() -> None:
    parsed = parse_output(fixture_text("scenario1_valid.json"))
    assert parsed is not None and parsed.intent is not None
    assert parsed.intent.type.value == "REDUCE_INSTALLMENT"
    assert parsed.facts[0].field == "monthly_payment_capacity" and parsed.facts[0].value == 120000
    assert parse_output(fixture_text("invalid_schema.txt")) is None
    assert parse_output(json.dumps({"schema_version": "1", "extra": 1})) is None
    assert parse_output('{"facts": [{"field": "x", "value": 1, "evidence_refs": []}]}') is None


async def test_llm_call_event_fields() -> None:
    store = InMemoryRunStore()
    fake = FakeLLMClient(fixture_text("scenario1_valid.json"), model="m-1")
    result = await analyze(fake, guarded(), store, CTX, attempt=1)
    assert result.output is not None and len(fake.requests) == 1
    (event,) = store.all_events()
    assert (event.event, event.step, event.status) == ("llm.call", "analyzer", "ok")
    assert event.duration_ms is not None and event.error_code is None
    assert set(event.data) == {
        "provider", "model", "input_tokens", "output_tokens", "retries", "timeout", "stop_reason",
        "mode", "prompt_version", "attempt", "cost_usd",
    }
    assert event.data["provider"] == "fake" and event.data["attempt"] == 1
    assert event.data["prompt_version"] == PROMPT_VERSION and event.data["timeout"] is False


async def test_llm_failure_emits_error_event_and_reraises() -> None:
    store = InMemoryRunStore()
    fake = FakeLLMClient(AppError(ErrorCode.LLM_TIMEOUT, "slow"))
    with pytest.raises(AppError):
        await analyze(fake, guarded(), store, CTX, attempt=2)
    (event,) = store.all_events()
    assert event.status == "error" and event.error_code == "LLM_TIMEOUT"
    assert event.data["timeout"] is True and event.data["attempt"] == 2
    assert event.data["input_tokens"] is None
