"""The LLM port (ADR-006, ADR-012): the Analyzer depends on this, never on an HTTP API."""

from __future__ import annotations

from typing import Protocol

from app.llm.models import LLMRequest, LLMResponse


class LLMClient(Protocol):
    provider: str
    model: str

    async def complete(self, request: LLMRequest) -> LLMResponse: ...
