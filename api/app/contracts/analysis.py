"""Structured output of the Context Intelligence LLM step (validated by the RF-07 guardrails)."""

from __future__ import annotations

from pydantic import Field

from app.contracts.common import Frozen, SchemaVersion
from app.contracts.state import Conflict, FactValue, Hypothesis, Intent


class AnalysisFact(Frozen):
    """A value taken from the text. `value` may be null when the text does not contain it.

    Nothing here is official data: financial values are checked by the Output Guardrails.
    """

    field: str
    value: FactValue
    evidence_refs: list[str] = Field(min_length=1)


class AnalysisOutput(Frozen):
    schema_version: SchemaVersion = "1"
    intent: Intent | None = None
    facts: list[AnalysisFact] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
