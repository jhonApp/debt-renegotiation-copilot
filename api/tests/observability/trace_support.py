"""Support for the step-level tracing tests (RF-16): fake sink, event and response factories."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from app.contracts import DecisionResponse, ReadinessStatus
from app.contracts.mcp_tools import RuleOutcome
from app.observability import EventContext, make_event
from app.observability.events import FORBIDDEN_KEYS, Event
from app.observability.langfuse_llm import GenerationRecord
from app.observability.turn_bag import TurnBag
from app.observability.turn_trace import TurnRecord
from tests.decision.states import readiness_result
from tests.http.fakes import decision_for, record_for
from tests.observability.trace_replay import FIXTURE, replay_fixture  # noqa: F401

T0 = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)
SESSION = UUID("5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10")
CTX = EventContext(
    trace_id="t-1", session_id=str(SESSION), manager_id="mgr-001", customer_id="cus-001",
    context_version=2,
)


class FakeTraceSink:
    """Satisfies `TraceSink`: keeps the turns it received."""

    def __init__(self, *, error: Exception | None = None) -> None:
        self.turns: list[TurnRecord] = []
        self.flushes: list[float] = []
        self.error = error

    def record_turn(self, turn: TurnRecord) -> None:
        if self.error is not None:
            raise self.error
        self.turns.append(turn)

    def flush(self, timeout_s: float) -> None:
        self.flushes.append(timeout_s)


def at(ms: float) -> datetime:
    return T0 + timedelta(milliseconds=ms)


def ev(
    event: str, step: str, end_ms: float, dur_ms: int | None = None, status: str = "ok",
    code: str | None = None, ctx: EventContext = CTX, payload: dict[str, Any] | None = None,
    **data: Any,
) -> Event:
    """An event that ended `end_ms` after T0 and lasted `dur_ms`.

    `payload` sets data keys that clash with `make_event` keywords (a `status` key).
    """
    base = make_event(
        ctx, event, step, status, duration_ms=dur_ms, error_code=code, now=at(end_ms), **data
    )
    return replace(base, data={**base.data, **(payload or {})}) if payload else base


def timeline(*, status: str = "READY") -> list[Event]:
    """A full READY turn (times in ms). The Analyzer runs 100..400 and the node 0..425."""
    events = [
        ev("run.start", "run", 0),
        ev("session.load", "session", 10, 10, found=True, version=1),
        ev("mcp.call", "mcp", 60, 40, tool="get_customer_context", retries=0),
        ev("rag.search", "rag", 90, 20, top_k=3, scope="own+institutional", doc_ids=["d1"],
           scores=[0.9], empty=False),
        ev("context.validator", "validator", 95, missing=0, conflict=0, stale=0),
        ev("guardrail.input", "guardrail_input", 96, message_chars=42, blocks=2),
        ev("llm.call", "analyzer", 400, 300, provider="p", model="m", input_tokens=900,
           output_tokens=120, retries=0, stop_reason="stop", mode="recorded",
           prompt_version="ctx-analyzer-v2", attempt=1, cost_usd=0.0004),
        ev("guardrail.output", "guardrail_output", 401, outcome="accepted", retry_used=False),
        ev("session.save", "session", 420, 15, conflict=False),
        ev("node.context_intelligence", "context_intelligence", 425, 425),
        ev("mcp.call", "mcp", 500, 60, tool="validate_decision_readiness", retries=0),
        ev("readiness.result", "readiness", 505, 70, payload={"status": status, "blocker_fields": []}),
        ev("routing.decision", "routing", 506, route="SIMULATE", readiness_status=status),
        ev("investigation.result", "investigation", 507, topic_codes=[]),
    ]
    if status == "READY":
        events += [
            ev("mcp.call", "mcp", 560, 40, tool="simulate_renegotiation", retries=0),
            ev("simulation.result", "simulation", 565, 50, payload={"status": "SUCCESS"}, scenario_count=2),
        ]
    events += [
        ev("response.validation", "response", 566, valid=True, violated_rules=[]),
        ev("persist.decision", "persist", 580, 8),
        ev("node.decision", "decision", 585, 160),
        ev("run.end", "run", 590, 590, readiness_status=status, route="SIMULATE",
           simulation_status="SUCCESS" if status == "READY" else None, error_count=0),
    ]
    return events


def response_for(status: str = "READY", *, rules: bool = True) -> DecisionResponse:
    record = record_for(
        __import__("app.contracts", fromlist=["MessageRequest"]).MessageRequest(
            session_id=SESSION, customer_id="cus-001", message="x"
        ),
        version=2,
    )
    response = decision_for(record, status)
    if rules:
        readiness = readiness_result(status, version=2).model_copy(
            update={"rules": [RuleOutcome(rule_id="R1", result="PASS"), RuleOutcome(rule_id="R2", result="PASS")]}  # type: ignore[arg-type]
        )
        response = response.model_copy(update={"readiness": readiness})
    assert response.readiness.status is ReadinessStatus(status)
    return response


def generation(*, text: bool = False, status: str = "ok", code: str | None = None) -> GenerationRecord:
    return GenerationRecord(
        name="llm.complete", provider="p", model="m", duration_ms=290, status=status,
        trace_id="t-1", session_id=str(SESSION), input_tokens=900, output_tokens=120,
        cost_usd=0.0004, stop_reason="stop", retries=0, error_code=code,
        input_text="SYSTEM PROMPT TEXT" if text else None,
        output_text="MODEL ANSWER TEXT" if text else None,
    )


def bag_for(
    events: list[Event] | None = None, *, payloads: bool = False, status: str = "READY",
    response: bool = True, with_generation: bool = True, message: str = "texto do gerente",
) -> TurnBag:
    bag = TurnBag(trace_id="t-1", include_payloads=payloads)
    bag.events = events if events is not None else timeline(status=status)
    bag.message_chars = len(message)
    bag.manager_message = message if payloads else None
    bag.response = response_for(status) if response else None
    if with_generation:
        bag.generations.append((generation(text=payloads), at(399)))
    return bag


def walk_strings(value: Any) -> list[str]:
    """Every string (keys and values) inside a nested structure."""
    out: list[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            out.append(str(k))
            out.extend(walk_strings(v))
    elif isinstance(value, (list, tuple)):
        for v in value:
            out.extend(walk_strings(v))
    elif isinstance(value, str):
        out.append(value)
    return out


def turn_payloads(turn: TurnRecord) -> list[Any]:
    """Every exported dict and string of a turn."""
    parts: list[Any] = [turn.input, turn.output, turn.metadata, list(turn.tags)]
    for obs in turn.observations:
        parts += [obs.input, obs.output, obs.metadata, obs.status_message, obs.name]
    return parts


def forbidden_keys_in(turn: TurnRecord) -> set[str]:
    def keys(value: Any) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {k for v in value.values() for k in keys(v)}
        if isinstance(value, list):
            return {k for v in value for k in keys(v)}
        return set()

    found: set[str] = set()
    for part in turn_payloads(turn):
        found |= keys(part) & FORBIDDEN_KEYS
    return found


# ------------------------------------------------------------------ recorded turn (live check)

def write_fixture() -> None:  # pragma: no cover - how the fixture was recorded
    """Regenerate the fixture: a sanitized READY turn of the fictional dataset, no model call."""
    import json

    gen = generation()
    data = {
        "events": [e.to_dict() for e in timeline()],
        "generation": {**gen.__dict__, "arrived_ms": 399},
        "response": response_for("READY").model_dump(mode="json"),
    }
    FIXTURE.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
