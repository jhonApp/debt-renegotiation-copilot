"""Per-turn collector for step-level tracing (ADR-019).

`WorkflowRunner` creates one `TurnBag` per manager turn when tracing is on and binds it to the
current task, as `trace_context.py` does for the run's context. The trace observer appends the
turn's events, the recorder sink appends model generations and a few hooks append step inputs and
outputs. Without a bag every helper here is a no-op, so the hooks cost nothing with the flag off.
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from app.observability.events import Event
from app.observability.langfuse_llm import GenerationRecord

if TYPE_CHECKING:
    from app.contracts import DecisionResponse


@dataclass
class TurnBag:
    """Everything one turn leaves for the trace builder. Dropped with the contextvar reset."""

    trace_id: str
    include_payloads: bool = False
    events: list[Event] = field(default_factory=list)
    generations: list[tuple[GenerationRecord, datetime]] = field(default_factory=list)
    notes: dict[str, list[tuple[Any, Any]]] = field(default_factory=dict)
    message_chars: int | None = None
    manager_message: str | None = None  # kept only when payloads are on
    response: DecisionResponse | None = None

    def add_generation(self, generation: GenerationRecord) -> None:
        self.generations.append((generation, datetime.now(UTC)))


_TURN_BAG: ContextVar[TurnBag | None] = ContextVar("turn_bag", default=None)


def set_turn_bag(bag: TurnBag) -> Token[TurnBag | None]:
    return _TURN_BAG.set(bag)


def reset_turn_bag(token: Token[TurnBag | None]) -> None:
    _TURN_BAG.reset(token)


def current_turn_bag() -> TurnBag | None:
    return _TURN_BAG.get()


def note_step(key: str, input: object, output: object) -> None:  # noqa: A002
    """Remember the input and output of one step. No-op without a bag or with payloads off.

    Values are stored as given and only read by the builder, which sanitizes them. Never raises.
    """
    bag = _TURN_BAG.get()
    if bag is None or not bag.include_payloads:
        return
    try:
        bag.notes.setdefault(key, []).append((input, output))
    except Exception:  # noqa: BLE001 - tracing never breaks a turn
        return
