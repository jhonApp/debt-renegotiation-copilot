"""Live check of the Analyzer eval against the real model (AC-13, ADR-010 L5). Never runs unasked.

Needs OPENROUTER_API_KEY, LLM_MODEL and LIVE_APPROVED=1 in the process environment (it never reads
`.env.local`). The cost cap is the harness maximum, US$0.25, enforced by the cost guard and
asserted. The key is never printed. Run with: pytest -m live tests/test_baseline_live.py -s
"""

from __future__ import annotations

import json
import math
import os
from typing import Any

import pytest

from app.llm import OpenRouterClient
from evals.analyzer_run import run_analyzer_suite
from evals.budget import MAX_COST_CAP_USD, CostGuard
from evals.dataset import load_dataset
from evals.report import build_report, render_markdown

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


def numbers_only(value: Any) -> None:
    """Every metric is a number or null, and none is NaN."""
    if isinstance(value, dict):
        for item in value.values():
            numbers_only(item)
    elif isinstance(value, float):
        assert not math.isnan(value)


async def test_live_analyzer_eval_within_cap() -> None:
    key, model = os.environ["OPENROUTER_API_KEY"], os.environ["LLM_MODEL"]
    client = OpenRouterClient(
        key, model, base_url=os.environ.get("LLM_BASE_URL") or "https://openrouter.ai/api/v1",
        timeout_s=60.0, max_retries=1,
    )
    dataset = load_dataset()
    guard = CostGuard(MAX_COST_CAP_USD)
    result = await run_analyzer_suite(dataset, lambda case, repeat: client, 1, guard)
    report = build_report(
        llm_mode="real", provider=client.provider, model=client.model, k=1,
        cost_cap_usd=MAX_COST_CAP_USD, dataset_version=dataset.manifest.dataset_version,
        commit="live-check", analyzer=result, rag=None,
    )
    text = json.dumps(report) + render_markdown(report)
    section = report["suites"]["analyzer"]
    assert report["status"] == "ok" and report["llm_mode"] == "real" and report["model"]
    assert report["calls"] > 0 and len(result.cases) == len(dataset.analyzer)
    assert report["cost_usd"] is not None and 0 < report["cost_usd"] <= MAX_COST_CAP_USD
    flow = section["flow"]
    assert flow["avg_input_tokens"] > 0 and flow["avg_output_tokens"] > 0
    numbers_only(section["metrics"])
    assert key not in text and "untrusted_message" not in text  # no key, no prompt, no model text
    print(  # evidence, shown and not asserted
        {"model": report["model"], "prompt_version": report["prompt_version"],
         "dataset_version": report["dataset_version"], "k": 1, "calls": report["calls"],
         "cost_usd": report["cost_usd"], "cap_usd": MAX_COST_CAP_USD,
         "metrics_all": section["metrics"]["all"], "flow": flow}
    )
