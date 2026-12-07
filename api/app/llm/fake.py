"""Test adapter: replays scripted or recorded outputs and records every request."""

from __future__ import annotations

import asyncio
from pathlib import Path

from app.errors import AppError
from app.llm.models import LLMRequest, LLMResponse

Scripted = str | LLMResponse | AppError


class FakeLLMClient:
    """Answers from a script, one item per call; the last item repeats when the script runs out.

    A string is the response text, an `LLMResponse` is returned as is and an `AppError` is raised.
    `gate`, when set, blocks every call until the event is set (concurrency tests); `arrivals`
    counts the calls that reached the client.
    """

    provider = "fake"

    def __init__(
        self,
        *script: Scripted,
        model: str = "fake-model",
        gate: asyncio.Event | None = None,
    ) -> None:
        self.model = model
        self.requests: list[LLMRequest] = []
        self.arrivals = 0
        self.gate = gate
        self._script: list[Scripted] = list(script)
        self._index = 0

    @classmethod
    def from_fixtures(cls, *paths: Path, model: str = "fake-model") -> FakeLLMClient:
        """Build a client that replays the text of recorded fixture files, in order."""
        return cls(*(p.read_text(encoding="utf-8") for p in paths), model=model)

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        self.arrivals += 1
        if self.gate is not None:
            await self.gate.wait()
        if not self._script:
            raise AssertionError("FakeLLMClient has no scripted response")
        item = self._script[min(self._index, len(self._script) - 1)]
        self._index += 1
        if isinstance(item, AppError):
            raise item
        if isinstance(item, LLMResponse):
            return item
        return LLMResponse(
            text=item, input_tokens=max(1, len(request.user) // 4),
            output_tokens=max(1, len(item) // 4), stop_reason="end", mode="json_schema",
            model=self.model, retries=0, cost_usd=None,
        )
