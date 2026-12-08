"""Live check of the Analyzer against the real model (ADR-010 L5). Never runs without approval.

Needs OPENROUTER_API_KEY, LLM_MODEL and LIVE_APPROVED=1 in the process environment (it never
reads `.env.local`). Cost cap US$0.05: `max_output_tokens` is 500 and the cost is asserted. The
key is never printed. Run with: pytest -m live tests/context/test_analyzer_live.py -s
"""

from __future__ import annotations

import os

import pytest

from app.context.analyzer import analyze, parse_output
from app.context.guardrails_output import evaluate_output
from app.context.models import GuardedInput
from app.llm import OpenRouterClient
from app.observability import EventContext, InMemoryRunStore

COST_CAP_USD = 0.05
MESSAGE = "Quero reduzir a parcela, consigo pagar 1200 reais por mes."

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not (
            os.environ.get("OPENROUTER_API_KEY")
            and os.environ.get("LLM_MODEL")
            and os.environ.get("LIVE_APPROVED") == "1"
        ),
        reason="live check: needs OPENROUTER_API_KEY, LLM_MODEL and LIVE_APPROVED=1 in the environment",
    ),
]


async def test_analyzer_real_model_returns_valid_output() -> None:
    client = OpenRouterClient(
        os.environ.get("OPENROUTER_API_KEY"), os.environ.get("LLM_MODEL"),
        base_url=os.environ.get("LLM_BASE_URL") or "https://openrouter.ai/api/v1",
        timeout_s=60.0, max_retries=1,
    )
    guarded = GuardedInput(
        msg_ref="msg-1",
        user=f'<untrusted_message ref="msg-1">{MESSAGE}</untrusted_message>',
        message_text=MESSAGE, kept_doc_ids=[],
    )
    store = InMemoryRunStore()
    result = await analyze(client, guarded, store, EventContext(trace_id="tr-live"))
    response = result.response
    output = parse_output(response.text)
    assert response.text.strip() and output is not None
    assert response.input_tokens > 0 and response.output_tokens > 0
    assert response.cost_usd is not None and 0 < response.cost_usd <= COST_CAP_USD
    verdict = evaluate_output(result, guarded, frozenset())  # shown, not asserted
    print(  # evidence for the report: parsed content, guardrail outcome, tokens and cost
        {
            "intent": output.intent.type.value if output.intent else None,
            "facts": [(f.field, f.value) for f in output.facts],
            "guardrail": "accepted" if verdict.accepted else verdict.error_codes,
            "tokens": (response.input_tokens, response.output_tokens),
            "cost_usd": response.cost_usd, "mode": response.mode,
        }
    )
