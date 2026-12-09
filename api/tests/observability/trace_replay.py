"""Replay of the recorded turn (fixtures/turn_events.json) into a trace observer.

Light on purpose: it imports only `app`, so the live check can run in the api container, whose image
has no test dependencies.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.contracts import DecisionResponse
from app.observability.events import Event
from app.observability.langfuse_llm import GenerationRecord
from app.observability.turn_bag import TurnBag, reset_turn_bag, set_turn_bag

FIXTURE = Path(__file__).parent / "fixtures" / "turn_events.json"
T0 = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)  # the clock of the recorded events


def replay_fixture(observer: Any, *, trace_id: str, session_id: str) -> TurnBag:
    """Feed the recorded turn to `observer` as the runner would, shifted to now with fresh ids."""
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    shift = datetime.now(UTC) - T0
    bag = TurnBag(trace_id=trace_id, include_payloads=False, message_chars=42)
    bag.response = DecisionResponse.model_validate(raw["response"])
    recorded = raw["generation"]
    arrived = recorded.pop("arrived_ms")
    bag.generations.append((
        GenerationRecord(**{**recorded, "trace_id": trace_id, "session_id": session_id}),
        T0 + timedelta(milliseconds=arrived) + shift,
    ))
    token = set_turn_bag(bag)
    try:
        for item in raw["events"]:
            stamp = datetime.fromisoformat(item["ts"].replace("Z", "+00:00")) + shift
            event = Event(**{
                **item, "trace_id": trace_id, "session_id": session_id,
                "ts": stamp.isoformat().replace("+00:00", "Z"),
            })
            observer.emit(event)
    finally:
        reset_turn_bag(token)
    return bag
