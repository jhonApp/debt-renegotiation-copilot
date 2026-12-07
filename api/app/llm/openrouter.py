"""OpenRouter adapter over httpx: chat completions with a JSON schema response format.

The API key is only sent in the Authorization header: it is never part of `repr`, of an error
message or of a log line. Errors never carry the request, the response body or the prompt.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from app.config import Settings
from app.errors import AppError, ConfigError, ErrorCode
from app.llm.models import LLMMode, LLMRequest, LLMResponse, StopReason

_FINISH: dict[str, StopReason] = {"stop": "end", "length": "length", "content_filter": "filter"}
_JSON_ONLY = (
    "Reply with a single JSON object and nothing else. It must match this JSON schema:\n"
)


class OpenRouterClient:
    provider = "openrouter"

    def __init__(
        self,
        api_key: str | None,
        model: str | None,
        *,
        base_url: str = "https://openrouter.ai/api/v1",
        timeout_s: float = 60.0,
        max_retries: int = 1,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        backoff_s: float = 0.5,
    ) -> None:
        if not api_key:
            raise ConfigError("OPENROUTER_API_KEY is required to build the OpenRouter client")
        if not model:
            raise ConfigError("LLM_MODEL is required to build the OpenRouter client")
        self.model = model
        self._api_key = api_key
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._timeout_s = timeout_s
        self._max_retries = max_retries
        self._transport = transport
        self._sleep = sleep
        self._backoff_s = backoff_s

    @classmethod
    def from_settings(
        cls, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> OpenRouterClient:
        return cls(
            settings.openrouter_api_key, settings.llm_model, base_url=settings.llm_base_url,
            timeout_s=settings.llm_timeout_s, max_retries=settings.llm_max_retries,
            transport=transport,
        )

    def __repr__(self) -> str:
        return f"OpenRouterClient(model={self.model!r}, url={self._url!r})"

    # ------------------------------------------------------------------ the one call path

    async def complete(self, request: LLMRequest) -> LLMResponse:
        mode: LLMMode = "json_schema"
        retries = 0
        response, used = await self._post(self._payload(request, mode))
        retries += used
        if response.status_code == 400 and "response_format" in response.text.lower():
            mode = "prompt_json"  # the provider rejected the schema: ask for JSON in the prompt
            response, used = await self._post(self._payload(request, mode))
            retries += used
        if response.status_code != 200:
            raise AppError(ErrorCode.LLM_BAD_RESPONSE, "the model provider rejected the request")
        return self._parse(response, mode, retries)

    def _payload(self, request: LLMRequest, mode: LLMMode) -> dict[str, Any]:
        system = request.system
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": request.temperature,
            "max_tokens": request.max_output_tokens,
            "usage": {"include": True},
        }
        if mode == "json_schema":
            name = str(request.response_schema.get("title", "Output"))
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": name, "strict": True, "schema": request.response_schema},
            }
        else:
            system = system + "\n\n" + _JSON_ONLY + json.dumps(request.response_schema)
        payload["messages"] = [
            {"role": "system", "content": system},
            {"role": "user", "content": request.user},
        ]
        return payload

    async def _post(self, payload: dict[str, Any]) -> tuple[httpx.Response, int]:
        """POST with bounded retries on timeouts, connection errors, 429 and 5xx."""
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        attempt = 0
        while True:
            code = ErrorCode.LLM_UNAVAILABLE
            response: httpx.Response | None = None
            try:
                async with httpx.AsyncClient(
                    transport=self._transport, timeout=self._timeout_s
                ) as http:
                    response = await http.post(self._url, json=payload, headers=headers)
            except httpx.TimeoutException:
                code = ErrorCode.LLM_TIMEOUT
            except httpx.HTTPError:
                code = ErrorCode.LLM_UNAVAILABLE
            if response is not None and response.status_code != 429 and response.status_code < 500:
                return response, attempt
            if attempt >= self._max_retries:
                message = (
                    "the model provider did not answer in time" if code is ErrorCode.LLM_TIMEOUT
                    else "the model provider is unavailable"
                )
                raise AppError(code, message)
            attempt += 1
            await self._sleep(self._backoff_s * 2 ** (attempt - 1))

    def _parse(self, response: httpx.Response, mode: LLMMode, retries: int) -> LLMResponse:
        def bad() -> AppError:
            return AppError(ErrorCode.LLM_BAD_RESPONSE, "the model provider answered badly")

        try:
            body = response.json()
            choice = body["choices"][0]
            text = choice["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise bad() from exc
        if not isinstance(text, str) or not text.strip():
            raise bad()
        usage = body.get("usage") if isinstance(body, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        cost = usage.get("cost")
        return LLMResponse(
            text=text,
            input_tokens=_count(usage.get("prompt_tokens")),
            output_tokens=_count(usage.get("completion_tokens")),
            stop_reason=_FINISH.get(str(choice.get("finish_reason")), "other"),
            mode=mode,
            model=str(body.get("model") or self.model),
            retries=retries,
            cost_usd=float(cost) if isinstance(cost, int | float) and not isinstance(cost, bool)
            else None,
        )


def _count(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0
