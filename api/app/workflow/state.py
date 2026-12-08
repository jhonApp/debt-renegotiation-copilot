"""State carried between the two nodes of the graph (spec Section 1)."""

from __future__ import annotations

from typing import TypedDict

from app.contracts import DecisionResponse, MessageRequest
from app.session import SessionRecord


class GraphState(TypedDict, total=False):
    """`request`, `manager_id` and `trace_id` are the input; the node outputs fill the rest."""

    request: MessageRequest
    manager_id: str
    trace_id: str
    record: SessionRecord  # set by context_intelligence
    decision: DecisionResponse  # set by decision
