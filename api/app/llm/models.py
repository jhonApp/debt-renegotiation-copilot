"""LLM request and response models (spec Section 5). Frozen; nothing here is a secret."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, StrictFloat, StrictInt

from app.contracts.common import Frozen

StopReason = Literal["end", "length", "filter", "other"]
LLMMode = Literal["json_schema", "prompt_json"]


class LLMRequest(Frozen):
    system: str
    user: str
    response_schema: dict[str, Any]
    max_output_tokens: StrictInt = Field(default=800, ge=1, le=8000)
    temperature: StrictFloat | StrictInt = 0


class LLMResponse(Frozen):
    text: str
    input_tokens: StrictInt = Field(ge=0)
    output_tokens: StrictInt = Field(ge=0)
    stop_reason: StopReason = "end"
    mode: LLMMode = "json_schema"
    model: str
    retries: StrictInt = Field(default=0, ge=0)
    cost_usd: float | None = None
