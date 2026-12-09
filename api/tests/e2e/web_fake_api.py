"""Test-only API entry for the browser checks of RF-11: the real stack with a scenario-aware fake.

Real Go MCP server, Postgres, session repository and RAG; only the model is replaced by the
recorded Analyzer outputs of `fixtures/llm/*.json`, chosen from the message text. Never imported by
`app/`. Run from `api/` with the environment of the session loaded:
`WEB_E2E_FAKE_LLM=1 python -m tests.e2e.web_fake_api` (port from API_PORT). It exits without the flag.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import app.composition as composition
from app.config import load_settings
from app.http import create_app
from app.llm import LLMRequest, LLMResponse
from tests.e2e.fake_llm_guard import require_fake_llm_flag

require_fake_llm_flag()

FIXTURES = Path(__file__).parent / "fixtures" / "llm"

# Message marker -> recorded model output. The first marker found wins.
_ROUTES: tuple[tuple[str, str], ...] = (
    ("nota operacional", "scenario6_malicious_doc.json"),
    ("renda e 8000", "scenario3_income_conflict.json"),
    ("renegociar minha divida", "scenario2_missing_capacity.json"),
    ("diminuir a parcela", "scenario1_happy.json"),
)
_DEFAULT = "scenario2_missing_capacity.json"


def fixture_for(text: str) -> str:
    lowered = text.lower()
    for marker, name in _ROUTES:
        if marker in lowered:
            return name
    return _DEFAULT


class ScenarioLLM:
    """Picks the recorded output from the message text inside the analyzer prompt."""

    provider = "fake"
    model = "fake-scenario-model"

    async def complete(self, request: LLMRequest) -> LLMResponse:
        text = (FIXTURES / fixture_for(request.user)).read_text(encoding="utf-8").strip()
        return LLMResponse(
            text=text, input_tokens=max(1, len(request.user) // 4),
            output_tokens=max(1, len(text) // 4), stop_reason="end", mode="json_schema",
            model=self.model, retries=0, cost_usd=None,
        )


def _build() -> composition.Deps:
    # Without a key `build_deps` wires `LlmUnavailable`; swap it for the fake and report it as set.
    original = composition.LlmUnavailable
    composition.LlmUnavailable = ScenarioLLM  # type: ignore[misc,assignment]
    try:
        deps = composition.build_deps(load_settings())
    finally:
        composition.LlmUnavailable = original
    return replace(deps, llm_configured=True)


app = create_app(_build())


def main() -> None:
    """Serve on API_PORT. A selector loop is needed by psycopg async on Windows."""
    import asyncio
    import os
    import selectors

    import uvicorn

    config = uvicorn.Config(
        app, host="127.0.0.1", port=int(os.environ.get("API_PORT", "8001")), log_level="info"
    )
    server = uvicorn.Server(config)
    factory = (
        (lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))
        if os.name == "nt" else None
    )
    with asyncio.Runner(loop_factory=factory) as runner:
        runner.run(server.serve())


if __name__ == "__main__":
    main()
