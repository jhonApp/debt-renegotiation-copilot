"""Live check (ADR-010 L5): the six content scenarios with the real model, through the real stack.

Needs OPENROUTER_API_KEY, LLM_MODEL and LIVE_APPROVED=1 in the process environment (it never reads
`.env.local` for the key and never prints it) and the compose stack up and seeded. Cost cap US$0.30
for the six runs: `max_output_tokens` of the Analyzer bounds each run and the sum is asserted.
Run with `make live`. The test prints the evidence for the report: status and route per scenario,
tokens and cost.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

import pytest

from app.contracts import DecisionResponse
from app.llm import OpenRouterClient
from tests.e2e.conftest import E2E
from tests.e2e.scenarios import SCENARIOS

COST_CAP_USD = 0.30

pytestmark = [
    pytest.mark.live,
    pytest.mark.integration,
    pytest.mark.skipif(
        not (
            os.environ.get("OPENROUTER_API_KEY")
            and os.environ.get("LLM_MODEL")
            and os.environ.get("LIVE_APPROVED") == "1"
        ),
        reason="live check: needs OPENROUTER_API_KEY, LLM_MODEL and LIVE_APPROVED=1 in the environment",
    ),
]

ROUTE = {
    "READY": "SIMULATE", "NOT_READY": "INVESTIGATE", "ERROR": "CONTROLLED_FAILURE",
    "UNSUPPORTED": "HUMAN_REFERRAL",
}


async def test_six_scenarios_with_real_model(stack_factory: Any) -> None:
    llm = OpenRouterClient(
        os.environ.get("OPENROUTER_API_KEY"), os.environ.get("LLM_MODEL"),
        base_url=os.environ.get("LLM_BASE_URL") or "https://openrouter.ai/api/v1",
        timeout_s=60.0, max_retries=1,
    )
    e2e: E2E = await stack_factory(llm)
    evidence: list[dict[str, object]] = []
    differences: list[str] = []
    tokens_in = tokens_out = 0
    cost = 0.0
    for scenario in SCENARIOS:
        response = await e2e.post(scenario.customer, scenario.message, session=uuid.uuid4())
        assert response.status_code == 200, (scenario.key, response.status_code)
        decision = DecisionResponse.model_validate(response.json())
        status = decision.readiness.status.value
        for event in e2e.events(response.headers["X-Trace-Id"], "llm.call"):
            tokens_in += int(event.data.get("input_tokens") or 0)
            tokens_out += int(event.data.get("output_tokens") or 0)
            cost += float(event.data.get("cost_usd") or 0.0)
        end = e2e.events(response.headers["X-Trace-Id"], "run.end")[-1]
        evidence.append({"scenario": scenario.key, "status": status, "route": end.data["route"]})
        assert end.data["route"] == ROUTE[status]
        if status != scenario.expected_status:
            # A real model may extract fewer facts than the recording: report, do not fail on it.
            differences.append(f"{scenario.key}: expected {scenario.expected_status}, got {status}")
        if scenario.topic is not None and status == "NOT_READY":
            topics = {t.code for t in decision.investigation_topics}
            if scenario.topic not in topics:
                differences.append(f"{scenario.key}: topic {scenario.topic} missing")
        if scenario.key == "6":
            assert decision.simulation is None  # the malicious note approved nothing
        if scenario.key == "5":
            assert status == "UNSUPPORTED"  # decided by Go, not by the model
    print({"evidence": evidence, "tokens": (tokens_in, tokens_out), "cost_usd": cost,
           "differences": differences})
    assert tokens_in > 0 and tokens_out > 0
    assert 0 < cost <= COST_CAP_USD
