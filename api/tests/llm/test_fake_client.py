import asyncio
from pathlib import Path

import pytest

from app.errors import AppError, ErrorCode
from app.llm import FakeLLMClient, LLMRequest, LLMResponse

FIXTURES = Path(__file__).resolve().parents[1] / "context" / "fixtures" / "llm"
REQUEST = LLMRequest(system="s", user="u", response_schema={"title": "AnalysisOutput"})


async def test_replays_fixture_and_records_request() -> None:
    fake = FakeLLMClient.from_fixtures(FIXTURES / "scenario1_valid.json")
    out = await fake.complete(REQUEST)
    assert '"REDUCE_INSTALLMENT"' in out.text and out.stop_reason == "end"
    assert fake.requests == [REQUEST] and fake.arrivals == 1
    assert fake.provider == "fake" and out.model == fake.model
    again = await fake.complete(REQUEST)  # the last item repeats
    assert again.text == out.text and len(fake.requests) == 2


async def test_scripted_failures_responses_and_order() -> None:
    err = AppError(ErrorCode.LLM_TIMEOUT, "slow")
    canned = LLMResponse(text="{}", input_tokens=3, output_tokens=2, model="m", cost_usd=0.01)
    fake = FakeLLMClient(err, canned, "last")
    with pytest.raises(AppError):
        await fake.complete(REQUEST)
    assert await fake.complete(REQUEST) is canned
    assert (await fake.complete(REQUEST)).text == "last"
    with pytest.raises(AssertionError):
        await FakeLLMClient().complete(REQUEST)


async def test_gate_blocks_until_released() -> None:
    gate = asyncio.Event()
    fake = FakeLLMClient("{}", gate=gate)
    task = asyncio.create_task(fake.complete(REQUEST))
    await asyncio.sleep(0.01)
    assert fake.arrivals == 1 and not task.done()
    gate.set()
    assert (await task).text == "{}"
