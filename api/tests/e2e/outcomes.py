"""Per-scenario outcome assertions shared by the fake-LLM run and the live run (AC-1 to AC-6).

The same function judges both, so a live run fails on a wrong status, route or blocker exactly as
the recorded run does.
"""

from __future__ import annotations

from typing import Any

from app.contracts import DecisionResponse
from app.observability import FORBIDDEN_KEYS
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


_DIAGNOSTIC_EVENTS = ("guardrail.input", "guardrail.output", "llm.call")
_SCALARS = (str, int, float, bool, type(None))


def _flat(data: dict[str, Any]) -> str:
    """Scalar entries only, sorted; forbidden keys (message, prompt, raw output...) never appear."""
    return " ".join(
        f"{k}={v}" for k, v in sorted(data.items())
        if isinstance(v, _SCALARS) and k not in FORBIDDEN_KEYS
    )


async def diagnostic(e2e: Any, response: Any, decision: DecisionResponse, customer: str) -> str:
    """A compact, text-free account of one run: why the status is what it is."""
    trace = response.headers["X-Trace-Id"]
    record = await e2e.reload(decision.session_id, customer)
    state = record.state
    lines = [
        f"readiness={decision.readiness.status.value} errors={[e.code for e in decision.errors]}",
        "blockers=" + str([
            f"{b.rule_id}:{b.field}:{b.type.value}:{b.resolution.value}" for b in decision.pending_blockers
        ]),
        "topics=" + str([t.code for t in decision.investigation_topics]),
        "facts=" + str([f"{f.field}[{f.source}]:confirmed={f.confirmed}" for f in state.facts]),
        f"intent={state.intent.type.value if state.intent else None}",
        "gaps=" + str([g.field for g in state.gaps]),
        "conflicts=" + str([f"{c.field}:blocking={c.blocking}" for c in state.conflicts]),
        f"analysis_status={state.analysis_status}",
    ]
    for event in e2e.events(trace):
        if event.event in _DIAGNOSTIC_EVENTS or event.status != "ok":
            lines.append(f"event {event.event} step={event.step} status={event.status} "
                         f"error_code={event.error_code} " + _flat(event.data))
    return "\n".join(lines)


def assert_with_diagnostic(
    scenario: Scenario, decision: DecisionResponse, route: str, diag: str
) -> None:
    try:
        assert_scenario_outcome(scenario, decision, route)
    except AssertionError as exc:
        raise AssertionError(f"{exc}\n--- diagnostic scenario {scenario.key} ---\n{diag}") from exc
