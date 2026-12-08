"""OpenRouter adapter over httpx.MockTransport: no network and no real key."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.contracts import AnalysisOutput
from app.errors import AppError, ConfigError, ErrorCode
from app.llm import LLMRequest, OpenRouterClient

KEY = "sk-or-test-SECRET-0123456789"
SCHEMA = AnalysisOutput.model_json_schema()
REQUEST = LLMRequest(system="sys", user="<untrusted_message ref=\"msg-1\">oi</untrusted_message>",
                     response_schema=SCHEMA, max_output_tokens=500)


def ok_body(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": "vendor/model-x",
        "choices": [{"message": {"content": "{\"schema_version\":\"1\"}"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 40, "completion_tokens": 9, "cost": 0.0004},
    }
    body.update(over)
    return body


class Recorder:
    """A mock transport that answers from a list of handlers and records the requests."""

    def __init__(self, *answers: Callable[[httpx.Request], httpx.Response]) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers[min(len(self.requests) - 1, len(self.answers) - 1)]
        return answer(request)

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self)


def reply(status: int = 200, body: Any = None) -> Callable[[httpx.Request], httpx.Response]:
    return lambda _r: httpx.Response(status, json=ok_body() if body is None else body)


def client(rec: Recorder, retries: int = 1, sleeps: list[float] | None = None) -> OpenRouterClient:
    async def sleep(seconds: float) -> None:
        if sleeps is not None:
            sleeps.append(seconds)

    return OpenRouterClient(
        KEY, "vendor/model-x", base_url="https://llm.test/api/v1/", timeout_s=7.0,
        max_retries=retries, transport=rec.transport, sleep=sleep,
    )


async def test_request_shape_uses_json_schema_and_temperature_zero() -> None:
    rec = Recorder(reply())
    out = await client(rec).complete(REQUEST)
    sent = rec.requests[0]
    body = json.loads(sent.content)
    assert str(sent.url) == "https://llm.test/api/v1/chat/completions"
    assert sent.headers["authorization"] == f"Bearer {KEY}"
    assert body["model"] == "vendor/model-x" and body["temperature"] == 0
    assert body["max_tokens"] == 500 and body["usage"] == {"include": True}
    fmt = body["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    assert fmt["json_schema"]["name"] == "AnalysisOutput"
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert out.mode == "json_schema"


async def test_transport_failures_retry_then_typed_error() -> None:
    sleeps: list[float] = []

    def boom(_r: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    def slow(_r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    rec = Recorder(boom)
    with pytest.raises(AppError) as down:
        await client(rec, retries=2, sleeps=sleeps).complete(REQUEST)
    assert down.value.code is ErrorCode.LLM_UNAVAILABLE and len(rec.requests) == 3
    assert sleeps == [0.5, 1.0]  # doubled per retry

    rec = Recorder(slow)
    with pytest.raises(AppError) as timeout:
        await client(rec, retries=1).complete(REQUEST)
    assert timeout.value.code is ErrorCode.LLM_TIMEOUT and len(rec.requests) == 2

    rec = Recorder(reply(503, {"error": "busy"}), reply(429, {"error": "slow down"}), reply())
    out = await client(rec, retries=2).complete(REQUEST)
    assert out.retries == 2 and len(rec.requests) == 3

    rec = Recorder(reply(500, {"error": "x"}))
    with pytest.raises(AppError) as server:
        await client(rec, retries=0).complete(REQUEST)
    assert server.value.code is ErrorCode.LLM_UNAVAILABLE and len(rec.requests) == 1


async def test_response_format_rejection_falls_back_to_prompt_json() -> None:
    rejected = reply(400, {"error": {"message": "response_format is not supported"}})
    rec = Recorder(rejected, reply())
    out = await client(rec, retries=0).complete(REQUEST)
    assert out.mode == "prompt_json" and out.retries == 0  # the fallback is not a retry
    first, second = (json.loads(r.content) for r in rec.requests)
    assert "response_format" in first and "response_format" not in second
    assert "JSON schema" in second["messages"][0]["content"]
    assert second["messages"][0]["content"].startswith("sys")


async def test_usage_stop_reason_and_cost_are_mapped() -> None:
    body = ok_body(choices=[{"message": {"content": "{}"}, "finish_reason": "length"}])
    out = await client(Recorder(reply(200, body))).complete(REQUEST)
    assert (out.input_tokens, out.output_tokens) == (40, 9)
    assert out.stop_reason == "length" and out.cost_usd == 0.0004 and out.model == "vendor/model-x"
    no_usage = ok_body(usage=None)
    out = await client(Recorder(reply(200, no_usage))).complete(REQUEST)
    assert (out.input_tokens, out.output_tokens, out.cost_usd) == (0, 0, None)
    filtered = ok_body(choices=[{"message": {"content": "{}"}, "finish_reason": "content_filter"}])
    assert (await client(Recorder(reply(200, filtered))).complete(REQUEST)).stop_reason == "filter"
    odd = ok_body(choices=[{"message": {"content": "{}"}, "finish_reason": "tool_calls"}])
    assert (await client(Recorder(reply(200, odd))).complete(REQUEST)).stop_reason == "other"


@pytest.mark.parametrize(
    "answer",
    [
        reply(200, {"choices": []}),
        reply(200, {"choices": [{"message": {"content": ""}}]}),
        reply(200, {"choices": [{"message": {"content": None}}]}),
        reply(200, ["not", "an", "object"]),
        lambda _r: httpx.Response(200, content=b"<html>not json</html>"),
        reply(401, {"error": "bad key"}),
        reply(400, {"error": "bad request"}),
    ],
)
async def test_bad_response_is_llm_bad_response(
    answer: Callable[[httpx.Request], httpx.Response],
) -> None:
    with pytest.raises(AppError) as info:
        await client(Recorder(answer)).complete(REQUEST)
    assert info.value.code is ErrorCode.LLM_BAD_RESPONSE


async def test_api_key_never_in_repr_errors_or_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    leaky = reply(401, {"error": f"invalid key {KEY}", "echo": REQUEST.user})
    seen: list[str] = []
    for answer in (leaky, reply(500, {"error": KEY})):
        with pytest.raises(AppError) as info:
            await client(Recorder(answer), retries=0).complete(REQUEST)
        seen += [str(info.value), repr(info.value), info.value.message]
    with pytest.raises(AppError) as info:
        await client(Recorder(lambda _r: (_ for _ in ()).throw(httpx.ConnectError(KEY)))).complete(
            REQUEST
        )
    seen += [str(info.value), repr(info.value)]
    seen += [repr(client(Recorder(reply()))), str(client(Recorder(reply())))]
    seen.append(caplog.text)
    assert all(KEY not in text for text in seen)
    assert all(REQUEST.user not in text for text in seen)


def test_missing_key_or_model_raises_config_error() -> None:
    with pytest.raises(ConfigError) as no_key:
        OpenRouterClient(None, "m")
    assert "OPENROUTER_API_KEY" in str(no_key.value)
    with pytest.raises(ConfigError) as no_model:
        OpenRouterClient(KEY, "")
    assert "LLM_MODEL" in str(no_model.value) and KEY not in str(no_model.value)
