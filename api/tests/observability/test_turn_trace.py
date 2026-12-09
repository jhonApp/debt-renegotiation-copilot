"""RF-16 builder tests: the pure tree, parents, timing, generation, rules, scenarios and scores."""

from __future__ import annotations

import inspect
from dataclasses import replace

import pytest

from app.contracts import ReadinessStatus
from app.observability.turn_bag import TurnBag
from app.observability.turn_trace import TurnRecord, build_turn
from tests.observability.trace_support import (
    CTX,
    at,
    bag_for,
    ev,
    generation,
    response_for,
    timeline,
)


def build(bag: TurnBag, payloads: bool = False) -> TurnRecord:
    return build_turn(bag, payloads)


def parent_of(turn: TurnRecord, name: str) -> str:
    by_id = {o.id: o for o in turn.observations}
    obs = next(o for o in turn.observations if o.name == name)
    return "manager_turn" if obs.parent_id == "root" else by_id[obs.parent_id].name


def test_langfuse_sdk_supports_the_calls_of_the_trace_sink() -> None:
    """Offline check of the installed SDK (ADR-019 evidence): which timing path is available."""
    pytest.importorskip("langfuse")
    import langfuse
    from langfuse import Langfuse
    from langfuse._client.span import LangfuseObservationWrapper

    # Explicit start time: not on `start_observation` in 5.3.0, so the direct path is out.
    assert "start_time" not in inspect.signature(Langfuse.start_observation).parameters
    # Explicit end time exists, and the public `tracer_provider` argument (contingency path 1).
    assert "end_time" in inspect.signature(LangfuseObservationWrapper.end).parameters
    assert "tracer_provider" in inspect.signature(Langfuse.__init__).parameters
    assert "span_exporter" in inspect.signature(Langfuse.__init__).parameters
    wrapper = inspect.signature(LangfuseObservationWrapper.__init__).parameters
    for name in ("otel_span", "langfuse_client", "as_type", "input", "output", "metadata",
                 "level", "status_message", "model", "usage_details", "cost_details"):
        assert name in wrapper, name
    # Trace-level attributes and scores.
    propagate = inspect.signature(langfuse.propagate_attributes).parameters
    for name in ("session_id", "user_id", "tags", "trace_name", "metadata"):
        assert name in propagate, name
    score = inspect.signature(Langfuse.create_score).parameters
    for name in ("name", "value", "trace_id", "data_type"):
        assert name in score, name
    from langfuse._client.attributes import LangfuseOtelSpanAttributes as A

    for attr in ("AS_ROOT", "TRACE_NAME", "TRACE_SESSION_ID", "TRACE_USER_ID", "TRACE_TAGS"):
        assert hasattr(A, attr), attr


def test_root_input_and_output_summaries() -> None:
    turn = build(bag_for())
    assert turn.name == "manager_turn"
    assert turn.input["message_chars"] == len("texto do gerente")
    assert set(turn.input) == {"message_chars", "customer", "session"}
    assert turn.output == {
        "status": "ok", "readiness_status": "READY", "route": "SIMULATE",
        "simulation_status": "SUCCESS", "scenario_count": 2, "topic_codes": [],
        "error_codes": [],
    }
    assert turn.start == at(0) and turn.end == at(590)


def test_tree_shape_and_parent_links() -> None:
    turn = build(bag_for())
    expected = {
        "node.context_intelligence": "manager_turn",
        "session.load": "node.context_intelligence",
        "mcp.call get_customer_context": "node.context_intelligence",
        "rag.search": "node.context_intelligence",
        "context.validator": "node.context_intelligence",
        "guardrail.input": "node.context_intelligence",
        "analyzer": "node.context_intelligence",
        "llm.complete": "analyzer",
        "guardrail.output": "node.context_intelligence",
        "session.save": "node.context_intelligence",
        "node.decision": "manager_turn",
        "readiness": "node.decision",
        "mcp.call validate_decision_readiness": "readiness",
        "routing": "node.decision",
        "investigation": "node.decision",
        "simulation": "node.decision",
        "mcp.call simulate_renegotiation": "simulation",
        "response.validation": "node.decision",
        "persist.decision": "node.decision",
    }
    for name, parent in expected.items():
        assert parent_of(turn, name) == parent, name
    types = {o.name: o.type for o in turn.observations}
    assert types["mcp.call get_customer_context"] == "tool"
    assert types["rag.search"] == "retriever" and types["llm.complete"] == "generation"
    assert types["guardrail.input"] == "event" and types["analyzer"] == "span"
    # parents always come before their children (the sink creates them in order)
    seen = {"root"}
    for obs in turn.observations:
        assert obs.parent_id in seen
        seen.add(obs.id)


def test_start_is_ts_minus_duration() -> None:
    turn = build(bag_for())
    session = next(o for o in turn.observations if o.name == "session.load")
    assert (session.start, session.end) == (at(0), at(10))
    point = next(o for o in turn.observations if o.name == "routing")
    assert point.start == point.end == at(506)


def test_containment_tolerance_two_ms() -> None:
    def child_parent(child_end: float, child_dur: int) -> str:
        events = [
            ev("run.start", "run", 0),
            ev("mcp.call", "mcp", child_end, child_dur, tool="t", retries=0),
            ev("node.decision", "decision", 100, 50),  # 50..100
            ev("run.end", "run", 101, 101),
        ]
        return parent_of(build(bag_for(events, with_generation=False)), "mcp.call t")

    assert child_parent(80, 31) == "node.decision"  # starts 49, 1 ms early: inside
    assert child_parent(80, 32) == "node.decision"  # starts 48, exactly 2 ms early: inside
    assert child_parent(80, 33) == "manager_turn"  # starts 47: 3 ms early, falls out


def test_retry_events_folded_under_the_call() -> None:
    events = [
        ev("run.start", "run", 0),
        ev("mcp.call", "mcp", 20, 20, status="retry", code="MCP_TIMEOUT", tool="t", retries=0),
        ev("mcp.call", "mcp", 60, 60, tool="t", retries=1),
        ev("run.end", "run", 61, 61),
    ]
    turn = build(bag_for(events, with_generation=False))
    call = next(o for o in turn.observations if o.name == "mcp.call t")
    assert call.metadata["retries"] == 1
    retry = [o for o in turn.observations if o.name == "retry"]
    assert len(retry) == 1 and retry[0].parent_id == call.id
    assert retry[0].output["error_code"] == "MCP_TIMEOUT"
    assert [o.name for o in turn.observations].count("mcp.call t") == 1


def test_rules_and_scenarios_from_the_response() -> None:
    turn = build(bag_for())
    assert parent_of(turn, "rule.R1") == "readiness" and parent_of(turn, "rule.R2") == "readiness"
    assert next(o for o in turn.observations if o.name == "rule.R1").output == {"result": "PASS"}
    scenario = next(o for o in turn.observations if o.name == "scenario.cond-B")
    assert parent_of(turn, scenario.name) == "simulation"
    assert scenario.output == {"fits_capacity": True}  # no amounts with payloads off
    assert scenario.input == {"condition_id": "cond-B"}
    on = build(bag_for(payloads=True), True)
    scenario_on = next(o for o in on.observations if o.name == "scenario.cond-B")
    assert scenario_on.output["installment_cents"] == 97500


def test_generation_nested_under_analyzer_per_attempt() -> None:
    first = ev("llm.call", "analyzer", 200, 100, attempt=1, prompt_version="v", mode="recorded")
    second = ev("llm.call", "analyzer", 350, 120, attempt=2, prompt_version="v", mode="recorded")
    events = [
        ev("run.start", "run", 0), first, second, ev("node.context_intelligence", "x", 360, 360),
        ev("run.end", "run", 361, 361),
    ]
    bag = bag_for(events, with_generation=False)
    bag.generations = [(generation(), at(199)), (generation(), at(349))]
    turn = build(bag)
    gens = [o for o in turn.observations if o.type == "generation"]
    analyzers = [o for o in turn.observations if o.name == "analyzer"]
    assert len(gens) == 2 and len(analyzers) == 2
    assert [g.parent_id for g in gens] == [a.id for a in analyzers]
    assert [g.metadata["attempt"] for g in gens] == [1, 2]
    g = gens[0]
    assert (g.model, g.usage, g.cost_usd) == ("m", {"input": 900, "output": 120}, 0.0004)
    assert g.metadata["stop_reason"] == "stop"
    assert [o for o in turn.observations if o.type == "generation" and o.parent_id == "root"] == []


def test_failed_mcp_call_marks_step_and_root() -> None:
    events = [
        ev("run.start", "run", 0),
        ev("mcp.call", "mcp", 40, 40, status="error", code="MCP_TIMEOUT", tool="t", retries=2),
        ev("node.context_intelligence", "x", 45, 45, status="error", code="MCP_TIMEOUT"),
        ev("run.end", "run", 46, 46, status="error", code="MCP_TIMEOUT"),
    ]
    turn = build(bag_for(events, response=False, with_generation=False))
    call = next(o for o in turn.observations if o.name == "mcp.call t")
    assert (call.level, call.status_message) == ("ERROR", "MCP_TIMEOUT")
    assert call.metadata["error_code"] == "MCP_TIMEOUT" and call.metadata["retries"] == 2
    assert (turn.level, turn.status_message) == ("ERROR", "MCP_TIMEOUT")
    assert turn.output["status"] == "error" and turn.output["error_codes"] == ["MCP_TIMEOUT"]
    assert turn.output["readiness_status"] == "ERROR"


def test_llm_error_and_fallback_turn() -> None:
    events = [
        ev("run.start", "run", 0),
        ev("llm.call", "analyzer", 100, 90, status="error", code="LLM_TIMEOUT", attempt=1,
           prompt_version="v"),
        ev("guardrail.output", "guardrail_output", 101, status="error", outcome="fallback"),
        ev("run.end", "run", 110, 110),
    ]
    bag = bag_for(events, with_generation=False)
    bag.generations = [(generation(status="error", code="LLM_TIMEOUT"), at(99))]
    turn = build(bag)
    analyzer = next(o for o in turn.observations if o.name == "analyzer")
    assert (analyzer.level, analyzer.status_message) == ("ERROR", "LLM_TIMEOUT")
    gen = next(o for o in turn.observations if o.type == "generation")
    assert gen.level == "ERROR" and gen.parent_id == analyzer.id
    fallback = next(o for o in turn.observations if o.name == "guardrail.output")
    assert fallback.level == "WARNING"  # a fallback outcome is not a failure of the step
    score = {s.name: s.value for s in turn.scores}
    assert score["analysis_accepted"] is False


@pytest.mark.parametrize("status", ["READY", "NOT_READY", "ERROR", "UNSUPPORTED"])
def test_scores_for_each_readiness_status(status: str) -> None:
    bag = bag_for(timeline(status="READY"), status="READY")
    bag.response = response_for("READY").model_copy(
        update={"readiness": response_for("READY").readiness.model_copy(
            update={"status": ReadinessStatus(status)}), "simulation": None}
    ) if status != "READY" else response_for("READY")
    turn = build(bag)
    scores = {s.name: s for s in turn.scores}
    assert scores["readiness_status"].value == status
    assert scores["readiness_status"].data_type == "CATEGORICAL"
    assert scores["tool_success"].data_type == "BOOLEAN" and scores["tool_success"].value is True
    assert scores["analysis_accepted"].value is True


def test_readiness_error_when_the_turn_failed_before_a_result() -> None:
    turn = build(bag_for(response=False))
    assert {s.name: s.value for s in turn.scores}["readiness_status"] == "ERROR"


def test_tool_success_false_on_any_failed_call() -> None:
    events = timeline()
    events[2] = ev("mcp.call", "mcp", 60, 40, status="error", code="MCP_UNAVAILABLE",
                   tool="get_customer_context", retries=0)
    turn = build(bag_for(events))
    assert {s.name: s.value for s in turn.scores}["tool_success"] is False


def test_analysis_accepted_absent_without_analyzer() -> None:
    events = [e for e in timeline() if e.event not in ("llm.call", "guardrail.output")]
    turn = build(bag_for(events, with_generation=False))
    assert "analysis_accepted" not in {s.name for s in turn.scores}


def test_tags_ids_and_metadata() -> None:
    turn = build(bag_for())
    assert turn.tags == ("prompt:ctx-analyzer-v2", "llm_mode:recorded",
                         "app:debt-renegotiation-copilot")
    assert turn.metadata["app_trace_id"] == "t-1" and turn.metadata["context_version"] == 2
    assert turn.user_id is not None and turn.user_id != "mgr-001"
    assert len(turn.trace_id) == 32 and replace(CTX).trace_id == "t-1"


def test_a_short_step_after_a_longer_one_does_not_adopt_it() -> None:
    """A nested step cannot outlast its parent, so a following 0 ms step is a sibling."""
    events = [
        ev("run.start", "run", 0),
        ev("mcp.call", "mcp", 100, 10, tool="t", retries=0),
        ev("session.save", "session", 100.5, 0),
        ev("run.end", "run", 101, 101),
    ]
    turn = build(bag_for(events, with_generation=False))
    assert parent_of(turn, "mcp.call t") == "manager_turn"
