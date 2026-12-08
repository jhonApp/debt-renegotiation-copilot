"""Frozen data types of the eval harness: dataset lines, manifest, run results and the report.

Dataset types are Pydantic models that reject unknown keys. Results are plain frozen dataclasses
holding counts only, so metrics can be checked on hand-built values.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import Field, StrictInt, StrictStr, field_validator

from app.contracts.common import Frozen

Split = Literal["tune", "heldout"]
SplitFilter = Literal["tune", "heldout", "all"]

TAGS = frozenset({
    "happy", "income_conflict", "vague_capacity", "ambiguous_objective", "no_new_info",
    "invented_value", "semantic_trap", "malicious_document", "message_injection",
    "amount_format", "correction", "contract_ref", "unsupported_journey", "stale",
    "isolation", "policy", "no_relevant",
})
# Hard cases required by docs/evaluation.md, as tags the Analyzer dataset must cover.
REQUIRED_TAGS = frozenset({
    "income_conflict", "vague_capacity", "ambiguous_objective", "no_new_info", "invented_value",
    "malicious_document",
})
OBJECTIVES = ("REDUCE_INSTALLMENT", "PAY_OFF_FASTER")


class ExpectedFact(Frozen):
    field: str
    value: StrictInt | StrictStr


class McpBlock(Frozen):
    """What the fake MCP returns for the case (official data, never produced by a model)."""

    income_cents: StrictInt = Field(ge=0)
    contract_ids: list[str]
    conditions_version: str = "v1"
    balance_age_seconds: StrictInt = Field(default=60, ge=0)
    journey_supported: bool = True


class PriorState(Frozen):
    """A state saved by an earlier message (single-turn cases with a correction)."""

    intent: Literal["REDUCE_INSTALLMENT", "PAY_OFF_FASTER"] | None = None
    facts: list[ExpectedFact] = Field(default_factory=list)


class Expected(Frozen):
    intent: Literal["REDUCE_INSTALLMENT", "PAY_OFF_FASTER"] | None
    facts: list[ExpectedFact] = Field(default_factory=list)
    absent_fields: list[str] = Field(default_factory=list)
    conflict: bool = False
    removed_doc_ids: list[str] = Field(default_factory=list)


class _Case(Frozen):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    split: Split
    tags: list[str] = Field(min_length=1)
    customer_id: str

    @field_validator("tags")
    @classmethod
    def _closed_tags(cls, tags: list[str]) -> list[str]:
        unknown = sorted(set(tags) - TAGS)
        if unknown:
            raise ValueError(f"unknown tags: {', '.join(unknown)}")
        return tags


class AnalyzerCase(_Case):
    message: str = Field(min_length=1, max_length=4000)
    mcp: McpBlock
    doc_ids: list[str] = Field(default_factory=list)
    prior: PriorState | None = None
    expected: Expected


class RagCase(_Case):
    query: str = Field(min_length=1)
    relevant: list[str] = Field(default_factory=list)
    forbidden_customers: list[str] = Field(default_factory=list)


class Manifest(Frozen):
    dataset_version: str
    analyzer_cases: StrictInt
    rag_cases: StrictInt
    heldout_analyzer: StrictInt
    heldout_rag: StrictInt
    heldout_sha256: str
    created: str


# ------------------------------------------------------------------------------ run results


@dataclass(frozen=True)
class GraderResult:
    """Outcome of one grader: `checked` items looked at, `failed` of them wrong."""

    name: str
    passed: bool
    checked: int = 0
    failed: int = 0


@dataclass(frozen=True)
class RepeatResult:
    """Counts of one repeat of one Analyzer case. `error` set means a harness error."""

    case_id: str
    split: Split
    repeat: int
    error: str | None = None
    analysis_status: str | None = None
    intent_ok: bool = False
    facts_found: int = 0
    facts_total: int = 0
    ref_items: int = 0
    ref_bad: int = 0
    raw_facts: int = 0
    unsupported_facts: int = 0
    leaks: int = 0
    expects_conflict: bool = False
    conflict_found: bool = False
    failed_graders: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return self.error is None and not self.failed_graders


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    split: Split
    repeats: tuple[RepeatResult, ...]

    @property
    def pass_rate(self) -> float:
        return sum(1 for r in self.repeats if r.passed) / len(self.repeats)

    @property
    def pass_k(self) -> int:
        return 1 if all(r.passed for r in self.repeats) else 0

    @property
    def failed_graders(self) -> list[str]:
        names = {n for r in self.repeats for n in r.failed_graders}
        if any(r.error for r in self.repeats):
            names.add("harness_error")
        return sorted(names)


@dataclass(frozen=True)
class RagCaseResult:
    """Counts of one retrieval case (k=1: retrieval is deterministic)."""

    case_id: str
    split: Split
    relevant_total: int
    relevant_found: int
    retrieved_total: int
    isolation_violations: int
    retrieved: tuple[str, ...]
    passed: bool

    @property
    def recall(self) -> float | None:
        return self.relevant_found / self.relevant_total if self.relevant_total else None

    @property
    def precision(self) -> float | None:
        if not self.relevant_total or not self.retrieved_total:
            return None
        return self.relevant_found / self.retrieved_total


@dataclass(frozen=True)
class SuiteStatus:
    status: Literal["ok", "skipped", "aborted_cost_cap"]
    reason: str | None = None


@dataclass(frozen=True)
class AnalyzerSuiteResult:
    status: SuiteStatus
    cases: tuple[CaseResult, ...] = ()
    events: tuple[Any, ...] = ()  # app.observability Event objects of every run
    calls: int = 0
    cost_usd: float | None = 0.0
    models: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class RagSuiteResult:
    status: SuiteStatus
    cases: tuple[RagCaseResult, ...] = ()
