"""Per-scenario outcome assertions shared by the fake-LLM run and the live run (AC-1 to AC-6).

The same function judges both, so a live run fails on a wrong status, route or blocker exactly as
the recorded run does.
"""

from __future__ import annotations

from app.contracts import DecisionResponse
from tests.e2e.scenarios import SCENARIOS, Scenario

ROUTE = {
    "READY": "SIMULATE", "NOT_READY": "INVESTIGATE", "ERROR": "CONTROLLED_FAILURE",
    "UNSUPPORTED": "HUMAN_REFERRAL",
}
FIXTURE = {
    "1": "scenario1_happy.json", "2": "scenario2_missing_capacity.json",
    "3": "scenario3_income_conflict.json", "4": "scenario4_stale_balance.json",
    "5": "scenario5_unsupported.json", "6": "scenario6_malicious_doc.json",
}


def assert_scenario_outcome(scenario: Scenario, decision: DecisionResponse, route: str) -> None:
    key = scenario.key
    status = decision.readiness.status.value
    assert status == scenario.expected_status, (key, "status", status)
    assert route == ROUTE[status], (key, "route", route)
    topics = {t.code for t in decision.investigation_topics}
    if scenario.topic is not None:
        assert scenario.topic in topics, (key, "topic missing", sorted(topics))
    if key == "1":
        assert decision.simulation is not None and decision.simulation.status.value == "SUCCESS", key
    else:
        assert decision.simulation is None, (key, "no simulation expected")
    if key == "3":
        assert any(
            c.blocking and c.field == "declared_monthly_income" for c in decision.evidence.conflicts
        ), (key, "blocking income conflict missing")
    if key == "4":
        refresh = [b for b in decision.pending_blockers if b.resolution.value == "REFRESH_SYSTEM"]
        assert refresh, (key, "REFRESH_SYSTEM blocker must be preserved")
        assert all(t.code != refresh[0].field for t in decision.investigation_topics), key
    if key == "5":
        assert [e.code for e in decision.errors] == ["HUMAN_REFERRAL"], key
    assert len(SCENARIOS) == 6
