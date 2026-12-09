"""Pure builder: one turn's bag becomes the observation tree that is sent to Langfuse (ADR-019).

No SDK and no I/O here. Events are emitted when a step ends, so an observation's interval is
`[ts - duration_ms, ts]` and its parent is the smallest enclosing interval among the observations
emitted after it. Durations are whole milliseconds, so a start may fall up to 2 ms before its
parent's start; ends are real timestamps and compared exactly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.observability.events import Event
from app.observability.langfuse_llm import GenerationRecord
from app.observability.trace_context import otel_trace_id, pseudonym
from app.observability.turn_bag import TurnBag
from app.observability.turn_summary import (
    analyzer_io,
    clean,
    generic_io,
    interval,
    level_for,
    mcp_io,
    rag_io,
    root_summary,
    strip_documents,
)

TOLERANCE = timedelta(milliseconds=2)
ROOT_NAME = "manager_turn"
ROOT_ID = "root"
APP_TAG = "app:debt-renegotiation-copilot"
GENERATION_NAME = "llm.complete"

# event name -> (observation name, observation type); unlisted events become plain events.
_KINDS: dict[str, tuple[str, str]] = {
    "node.context_intelligence": ("node.context_intelligence", "span"),
    "node.decision": ("node.decision", "span"),
    "session.load": ("session.load", "span"),
    "session.save": ("session.save", "span"),
    "persist.decision": ("persist.decision", "span"),
    "rag.search": ("rag.search", "retriever"),
    "context.validator": ("context.validator", "event"),
    "guardrail.input": ("guardrail.input", "event"),
    "guardrail.output": ("guardrail.output", "event"),
    "llm.call": ("analyzer", "span"),
    "readiness.result": ("readiness", "span"),
    "routing.decision": ("routing", "event"),
    "investigation.result": ("investigation", "event"),
    "simulation.result": ("simulation", "span"),
    "response.validation": ("response.validation", "event"),
}
_SKIPPED = frozenset({"run.start", "run.end"})


@dataclass(frozen=True)
class ObservationRecord:
    id: str
    parent_id: str  # ROOT_ID for children of the root
    name: str
    type: str  # span | tool | retriever | event | generation
    start: datetime
    end: datetime
    input: Any = None
    output: Any = None
    metadata: dict[str, Any] = field(default_factory=dict)
    level: str | None = None
    status_message: str | None = None
    model: str | None = None
    usage: dict[str, int] | None = None
    cost_usd: float | None = None


@dataclass(frozen=True)
class ScoreRecord:
    name: str
    value: str | bool
    data_type: str  # CATEGORICAL | BOOLEAN


@dataclass(frozen=True)
class TurnRecord:
    trace_id: str  # 32 lowercase hex characters
    name: str
    session_id: str | None
    user_id: str | None
    tags: tuple[str, ...]
    metadata: dict[str, Any]
    input: Any
    output: Any
    start: datetime
    end: datetime
    level: str | None
    status_message: str | None
    observations: tuple[ObservationRecord, ...]
    scores: tuple[ScoreRecord, ...]


@dataclass
class _Node:
    index: int
    name: str
    type: str
    start: datetime
    end: datetime
    event: Event | None = None
    input: Any = None
    output: Any = None
    metadata: dict[str, Any] = field(default_factory=dict)
    level: str | None = None
    status_message: str | None = None
    model: str | None = None
    usage: dict[str, int] | None = None
    cost_usd: float | None = None
    parent: _Node | None = None
    children: list[_Node] = field(default_factory=list)


def _base_metadata(event: Event) -> dict[str, Any]:
    meta: dict[str, Any] = {"status": event.status, "step": event.step}
    if event.duration_ms is not None:
        meta["duration_ms"] = event.duration_ms
    if event.error_code:
        meta["error_code"] = event.error_code
    return meta


def _node_for(
    index: int, event: Event, bag: TurnBag, counters: dict[str, int], payloads: bool
) -> _Node:
    start, end = interval(event)
    if event.event == "mcp.call":
        tool = str(event.data.get("tool"))
        key = f"mcp.{tool}"
        nth = counters.get(key, 0)
        counters[key] = nth + 1
        notes = bag.notes.get(key, [])
        inp, out = mcp_io(event, notes[nth] if nth < len(notes) else None, payloads)
        name, kind = f"mcp.call {tool}", "tool"
    elif event.event == "rag.search":
        nth = counters.get("rag.search", 0)
        counters["rag.search"] = nth + 1
        notes = bag.notes.get("rag.search", [])
        inp, out = rag_io(event, notes[nth] if nth < len(notes) else None, payloads)
        name, kind = _KINDS["rag.search"]
    elif event.event == "llm.call":
        inp, out = analyzer_io(event)
        name, kind = _KINDS["llm.call"]
    else:
        inp, out = generic_io(event)
        name, kind = _KINDS.get(event.event, (event.event, "event"))
    if event.duration_ms is None and kind == "span":
        kind = "event"
    level, message = level_for(event.status, event.error_code)
    return _Node(
        index=index, name=name, type=kind, start=start, end=end, event=event, input=inp,
        output=out, metadata=_base_metadata(event), level=level, status_message=message,
    )


def _duration(node: _Node) -> int:
    return (node.event.duration_ms or 0) if node.event is not None else 0


def _enclosing(node: _Node, nodes: list[_Node], slack: timedelta) -> _Node | None:
    best: _Node | None = None
    for cand in nodes:
        # Parents are emitted after their children, which also rules out cycles.
        if cand.index <= node.index or cand.type not in ("span", "tool", "retriever"):
            continue
        if cand.event is not None and cand.event.duration_ms is None:
            continue
        # A nested step cannot last longer than its parent (durations truncate alike).
        if _duration(node) > _duration(cand):
            continue
        if cand.start - slack <= node.start and cand.end >= node.end:
            if best is None or cand.end - cand.start < best.end - best.start:
                best = cand
    return best


def _assign_parents(nodes: list[_Node], root_children: list[_Node]) -> None:
    for node in nodes:
        best = _enclosing(node, nodes, TOLERANCE)
        if best is None:
            root_children.append(node)
        else:
            node.parent = best
            best.children.append(node)


def _fold_retries(nodes: list[_Node], retries: list[tuple[int, Event]]) -> None:
    for index, event in retries:
        start, end = interval(event)
        tool = event.data.get("tool")
        for node in nodes:
            ev = node.event
            if (
                ev is None or ev.event != "mcp.call" or ev.data.get("tool") != tool
                or node.index <= index or abs(node.start - start) > TOLERANCE
            ):
                continue
            child = _Node(
                index=index, name="retry", type="event", start=end, end=end, event=event,
                input={"tool": tool},
                output={"error_code": event.error_code, "retries": event.data.get("retries")},
                metadata=_base_metadata(event), parent=node,
            )
            node.children.append(child)
            break


def _place_generations(
    bag: TurnBag, nodes: list[_Node], root_children: list[_Node], payloads: bool
) -> None:
    analyzers = [n for n in nodes if n.event is not None and n.event.event == "llm.call"]
    for pos, (gen, arrived) in enumerate(bag.generations):
        node = _generation_node(gen, arrived, payloads, 10_000 + pos)
        if pos < len(analyzers):
            analyzer = analyzers[pos]
            data = analyzer.event.data if analyzer.event is not None else {}
            node.parent = analyzer
            analyzer.children.append(node)
            analyzer.metadata["attempt"] = data.get("attempt")
            node.metadata["prompt_version"] = data.get("prompt_version")
            node.metadata["attempt"] = data.get("attempt")
        else:
            root_children.append(node)


def _generation_node(gen: GenerationRecord, arrived: datetime, payloads: bool, index: int) -> _Node:
    usage = {
        k: v for k, v in (("input", gen.input_tokens), ("output", gen.output_tokens))
        if v is not None
    }
    meta: dict[str, Any] = {
        "provider": gen.provider, "stop_reason": gen.stop_reason, "retries": gen.retries,
        "duration_ms": gen.duration_ms, "error_code": gen.error_code,
    }
    if payloads and gen.input_text is not None:
        inp: Any = strip_documents(gen.input_text)  # retrieved text never leaves, even here
        out: Any = gen.output_text
    else:
        inp = {"provider": gen.provider, "model": gen.model}
        out = {
            "status": gen.status, "stop_reason": gen.stop_reason,
            "input_tokens": gen.input_tokens, "output_tokens": gen.output_tokens,
        }
    level, message = level_for(gen.status, gen.error_code)
    return _Node(
        index=index, name=gen.name or GENERATION_NAME, type="generation",
        start=arrived - timedelta(milliseconds=gen.duration_ms), end=arrived, input=inp,
        output=out, metadata={k: v for k, v in meta.items() if v is not None}, level=level,
        status_message=message, model=gen.model, usage=usage or None, cost_usd=gen.cost_usd,
    )


def _response_children(bag: TurnBag, nodes: list[_Node], payloads: bool) -> None:
    response = bag.response
    if response is None:
        return
    for node in nodes:
        if node.name == "readiness":
            for pos, rule in enumerate(response.readiness.rules):
                node.children.append(_Node(
                    index=20_000 + pos, name=f"rule.{rule.rule_id}", type="event",
                    start=node.end, end=node.end, input={"rule_id": rule.rule_id},
                    output={"result": rule.result.value}, parent=node,
                ))
        elif node.name == "simulation" and response.simulation is not None:
            for pos, scenario in enumerate(response.simulation.scenarios):
                out: dict[str, Any] = {"fits_capacity": scenario.fits_capacity}
                if payloads:
                    out.update(
                        term_months=scenario.term_months,
                        installment_cents=scenario.installment_cents,
                        total_cents=scenario.total_cents,
                    )
                node.children.append(_Node(
                    index=30_000 + pos, name=f"scenario.{scenario.condition_id}", type="event",
                    start=node.end, end=node.end, input={"condition_id": scenario.condition_id},
                    output=out, parent=node,
                ))


def _flatten(children: list[_Node], parent_id: str, out: list[ObservationRecord]) -> None:
    for node in sorted(children, key=lambda n: (n.start, n.index)):
        ident = f"o{len(out) + 1}"
        out.append(ObservationRecord(
            id=ident, parent_id=parent_id, name=node.name, type=node.type, start=node.start,
            end=node.end, input=clean(node.input), output=clean(node.output),
            metadata=clean(node.metadata), level=node.level, status_message=node.status_message,
            model=node.model, usage=node.usage, cost_usd=node.cost_usd,
        ))
        _flatten(node.children, ident, out)


def _scores(bag: TurnBag, events: list[Event]) -> tuple[ScoreRecord, ...]:
    scores = [ScoreRecord(
        "readiness_status",
        bag.response.readiness.status.value if bag.response is not None else "ERROR",
        "CATEGORICAL",
    )]
    calls = [e for e in events if e.event == "mcp.call" and e.status != "retry"]
    if calls:
        scores.append(ScoreRecord("tool_success", all(e.status == "ok" for e in calls), "BOOLEAN"))
    outputs = [e for e in events if e.event == "guardrail.output"]
    if outputs:
        scores.append(ScoreRecord(
            "analysis_accepted", outputs[-1].data.get("outcome") == "accepted", "BOOLEAN"
        ))
    return tuple(scores)


def build_turn(bag: TurnBag, include_payloads: bool) -> TurnRecord:
    """Turn the bag of one finished turn into the tree to export. Pure; may raise on bad input."""
    events = list(bag.events)
    nodes: list[_Node] = []
    retries: list[tuple[int, Event]] = []
    counters: dict[str, int] = {}
    for index, event in enumerate(events):
        if event.event in _SKIPPED:
            continue
        if event.event == "mcp.call" and event.status == "retry":
            retries.append((index, event))
            continue
        nodes.append(_node_for(index, event, bag, counters, include_payloads))
    top: list[_Node] = []
    _assign_parents(nodes, top)
    _fold_retries(nodes, retries)
    _place_generations(bag, nodes, top, include_payloads)
    _response_children(bag, nodes, include_payloads)
    for node in nodes:
        if node.event is not None and node.event.event == "mcp.call":
            node.metadata["retries"] = node.event.data.get("retries")
    observations: list[ObservationRecord] = []
    _flatten(top, ROOT_ID, observations)

    info = root_summary(bag, events, include_payloads)
    calls = [e for e in events if e.event == "llm.call"]
    tags: list[str] = []
    version = next(
        (e.data.get("prompt_version") for e in calls if e.data.get("prompt_version")), None
    )
    if version:
        tags.append(f"prompt:{version}")
    mode = next((e.data.get("mode") for e in reversed(calls) if e.data.get("mode")), None)
    if mode:
        tags.append(f"llm_mode:{mode}")
    tags.append(APP_TAG)
    metadata: dict[str, Any] = {
        "app_trace_id": bag.trace_id, "customer": info["customer"],
        "context_version": info["context_version"],
    }
    return TurnRecord(
        trace_id=f"{otel_trace_id(bag.trace_id):032x}", name=ROOT_NAME,
        session_id=info["session"], user_id=_user(events), tags=tuple(tags),
        metadata={k: v for k, v in metadata.items() if v is not None},
        input=clean(info["input"]), output=clean(info["output"]), start=info["start"],
        end=info["end"], level=info["level"], status_message=info["message"],
        observations=tuple(observations), scores=_scores(bag, events),
    )


def _user(events: list[Event]) -> str | None:
    manager = next((e.manager_id for e in events if e.manager_id), None)
    return pseudonym(manager)
