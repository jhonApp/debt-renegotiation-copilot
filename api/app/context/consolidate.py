"""Step 9 (pure part): build the new `ValidatedContextState` from the loaded state.

Order (spec Section 1): conversation facts, intent and objective fact, MCP refresh, hypotheses,
deterministic income conflict, gaps, sources, status. Nothing here calls a model or a service.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from app.contracts import (
    AnalysisOutput,
    Conflict,
    Fact,
    Gap,
    Hypothesis,
    Intent,
    Objective,
    Sources,
    ValidatedContextState,
)

MAX_HYPOTHESIS_CHARS = 200
MAX_HYPOTHESES_PER_RUN = 5
MAX_HYPOTHESES_KEPT = 10
REQUIRED_FIELDS = ("renegotiation_objective", "monthly_payment_capacity")
INCOME = "declared_monthly_income"


@dataclass(frozen=True)
class ConsolidateInput:
    loaded: ValidatedContextState
    context_version: int
    msg_ref: str
    now: datetime
    mcp_facts: list[Fact] = field(default_factory=list)  # empty when MCP failed
    mcp_retrieved_at: datetime | None = None
    output: AnalysisOutput | None = None  # the accepted, sanitized output
    kept_doc_ids: list[str] = field(default_factory=list)
    status: Literal["OK", "FALLBACK"] = "OK"
    tolerance_pct: float = 10.0


def _put(facts: list[Fact], new: Fact) -> None:
    """A new value of the same field and source replaces the old one (the manager corrects)."""
    facts[:] = [f for f in facts if not (f.field == new.field and f.source == new.source)]
    facts.append(new)


def _conversation_fact(name: str, value: str | int | bool | None, inp: ConsolidateInput) -> Fact:
    return Fact(
        field=name, value=value, source="conversation", as_of=inp.now, ref=inp.msg_ref,
        confirmed=True,
    )


def _hypotheses(inp: ConsolidateInput) -> list[Hypothesis]:
    fresh: list[Hypothesis] = []
    if inp.output is not None:
        for h in inp.output.hypotheses[:MAX_HYPOTHESES_PER_RUN]:
            fresh.append(Hypothesis(
                statement=h.statement[:MAX_HYPOTHESIS_CHARS], evidence_refs=h.evidence_refs
            ))
    merged: list[Hypothesis] = []
    seen: set[str] = set()
    for h in [*fresh, *inp.loaded.hypotheses]:  # newest first
        if h.statement not in seen:
            seen.add(h.statement)
            merged.append(h)
    return merged[:MAX_HYPOTHESES_KEPT]


def _income_conflicts(facts: list[Fact], tolerance_pct: float) -> list[Conflict]:
    mcp = next((f for f in facts if f.field == INCOME and f.source == "mcp"), None)
    said = next((f for f in facts if f.field == INCOME and f.source == "conversation"), None)
    if mcp is None or said is None:
        return []
    if not isinstance(mcp.value, int) or not isinstance(said.value, int):
        return []
    if abs(said.value - mcp.value) * 100 <= tolerance_pct * mcp.value:
        return []
    return [Conflict(
        field=INCOME, sources=[f"conversation:{said.ref}", "mcp"], blocking=True
    )]


def consolidate(inp: ConsolidateInput) -> ValidatedContextState:
    facts = list(inp.loaded.facts)
    intent = inp.loaded.intent
    out = inp.output
    if out is not None:
        for item in out.facts:  # (1) accepted conversation facts
            _put(facts, _conversation_fact(item.field, item.value, inp))
        objective = next((f for f in out.facts if f.field == "renegotiation_objective"), None)
        if out.intent is not None:  # (2) the accepted intent replaces the previous one
            intent = out.intent
        elif objective is not None and isinstance(objective.value, str):
            intent = Intent(type=Objective(objective.value), evidence_refs=objective.evidence_refs)
        if out.intent is not None or objective is not None:
            assert intent is not None
            _put(facts, _conversation_fact("renegotiation_objective", intent.type.value, inp))
    mcp_ok = bool(inp.mcp_facts)
    if mcp_ok:  # (3) refresh: official data replaces every earlier MCP fact
        facts = [f for f in facts if f.source != "mcp"] + list(inp.mcp_facts)
    conflicts = _income_conflicts(facts, inp.tolerance_pct) if mcp_ok else inp.loaded.conflicts
    confirmed = {f.field for f in facts if f.confirmed}
    return ValidatedContextState(
        session_id=inp.loaded.session_id,
        customer_id=inp.loaded.customer_id,
        context_version=inp.context_version,
        intent=intent,
        facts=facts,
        hypotheses=_hypotheses(inp),  # (4)
        conflicts=conflicts,  # (5)
        gaps=[Gap(field=name) for name in REQUIRED_FIELDS if name not in confirmed],  # (6)
        sources=Sources(
            mcp_as_of=inp.mcp_retrieved_at if mcp_ok else inp.loaded.sources.mcp_as_of,
            rag_doc_ids=list(dict.fromkeys(inp.kept_doc_ids)),  # one id per document
        ),  # (7)
        analysis_status=inp.status,  # (8)
    )
