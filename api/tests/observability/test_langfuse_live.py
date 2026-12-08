"""Live check of the Langfuse wrapper with a real model (AC-4). Never runs without approval.

Needs OPENROUTER_API_KEY, LLM_MODEL, LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_HOST and
LIVE_APPROVED=1 in the process environment (it never reads `.env.local`). At most 2 model calls
and US$ 0.01 in total. No key and no text is printed. Run with:
pytest -m live tests/observability/test_langfuse_live.py -s
"""

from __future__ import annotations

import os

import pytest

from app.config import load_settings
from app.llm import OpenRouterClient
from app.llm.models import LLMRequest
from app.observability import EventContext, reset_trace_context, set_trace_context, wrap_llm

COST_CAP_USD = 0.01
NEEDED = (
    "OPENROUTER_API_KEY", "LLM_MODEL", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY",
    "LANGFUSE_HOST",
)

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not (all(os.environ.get(n) for n in NEEDED) and os.environ.get("LIVE_APPROVED") == "1"),
        reason=f"live check: needs {', '.join(NEEDED)} and LIVE_APPROVED=1 in the environment",
    ),
]


async def test_generation_through_the_wrapper_with_a_real_model() -> None:
    settings = load_settings({
        "DATABASE_URL": "postgresql://u:p@localhost:5432/d",
        "LANGFUSE_ENABLED": "true",
        **{n: os.environ[n] for n in NEEDED},
    })
    client = wrap_llm(settings, OpenRouterClient.from_settings(settings))
    request = LLMRequest(
        system="Answer with a JSON object.",
        user="Reply with the JSON {\"ok\": true}. This is a fictional connectivity test.",
        response_schema={
            "type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"],
            "additionalProperties": False,
        },
        max_output_tokens=50,
    )
    token = set_trace_context(EventContext(trace_id="tr-live-rf10"))
    try:
        response = await client.complete(request)
    finally:
        reset_trace_context(token)
    client.flush()  # type: ignore[attr-defined]  # LangfuseLLMClient.flush; raises nothing
    assert response.text.strip()
    assert response.input_tokens > 0 and response.output_tokens > 0
    assert response.cost_usd is not None and 0 < response.cost_usd <= COST_CAP_USD
    print(  # evidence: where to look in Langfuse, never a key or text
        {
            "trace_id": "tr-live-rf10", "generation": "llm.complete", "model": response.model,
            "tokens": (response.input_tokens, response.output_tokens), "cost_usd": response.cost_usd,
        }
    )
