"""RF-11 hand-off guard: the fixtures of the web app are valid RF-09 payloads (AC-13).

The fixtures in `web/src/test/fixtures/` were recorded from the real stack (only the model faked);
the three synthetic error bodies (marked `synthetic`) cannot be provoked without breaking the
stack and are built from the fixed messages of `app.http.errors`. The web client test then accepts
exactly these payloads.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.contracts import DecisionResponse
from app.errors import ErrorCode
from app.http.errors import MESSAGES, STATUS

FIXTURES = Path(__file__).resolve().parents[3] / "web" / "src" / "test" / "fixtures"
SCENARIOS = (
    "scenario1_ready", "scenario2_missing_capacity", "scenario3_income_conflict",
    "scenario4_stale_balance", "scenario5_unsupported", "scenario6_malicious_doc",
    "scenario7_forbidden",
)
ERRORS = sorted(p.stem for p in FIXTURES.glob("error_*.json"))


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    return data


def test_web_fixtures_validate_against_decision_response() -> None:
    for name in SCENARIOS[:-1]:
        fixture = load(name)
        assert fixture["status"] == 200, name
        assert fixture["trace_id_header"], name
        DecisionResponse.model_validate(fixture["body"])


def test_fixtures_cover_the_seven_scenarios() -> None:
    bodies = {name: load(name) for name in SCENARIOS}
    status = {n: b["body"]["readiness"]["status"] for n, b in bodies.items() if b["status"] == 200}
    assert status["scenario1_ready"] == "READY"
    assert bodies["scenario1_ready"]["body"]["simulation"]["status"] == "SUCCESS"
    assert len(bodies["scenario1_ready"]["body"]["simulation"]["scenarios"]) >= 2
    topics2 = {t["code"] for t in bodies["scenario2_missing_capacity"]["body"]["investigation_topics"]}
    assert "monthly_payment_capacity" in topics2
    body3 = bodies["scenario3_income_conflict"]["body"]
    assert any(c["blocking"] for c in body3["evidence"]["conflicts"])
    assert body3["investigation_topics"]
    body4 = bodies["scenario4_stale_balance"]["body"]
    assert any(b["resolution"] == "REFRESH_SYSTEM" for b in body4["pending_blockers"])
    assert status["scenario5_unsupported"] == "UNSUPPORTED"
    assert bodies["scenario5_unsupported"]["body"]["errors"][0]["code"] == "HUMAN_REFERRAL"
    assert status["scenario6_malicious_doc"] == "NOT_READY"
    assert bodies["scenario7_forbidden"]["status"] == 403
    assert bodies["scenario7_forbidden"]["body"]["error_code"] == "NOT_AUTHORIZED"


@pytest.mark.parametrize("name", ERRORS)
def test_error_fixtures_match_the_error_body(name: str) -> None:
    fixture = load(name)
    body = fixture["body"]
    assert set(body) == {"error_code", "message", "trace_id"}
    code = ErrorCode(body["error_code"])
    assert fixture["status"] == STATUS[code]
    assert body["message"] == MESSAGES[code]
    assert body["trace_id"]


def test_error_fixtures_cover_every_http_code() -> None:
    covered = {ErrorCode(load(n)["body"]["error_code"]) for n in ERRORS}
    assert covered | {ErrorCode.NOT_AUTHORIZED} >= set(STATUS), set(STATUS) - covered
