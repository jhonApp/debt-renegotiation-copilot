"""The code graders of docs/evaluation.md as pure functions over parsed outputs and states.

Each returns a `GraderResult` (or `RetrievalGrade`) with counts. No network, no database and no
model: the labels come from the dataset. "Raw" means attempt 1 of the model, before the guardrails.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from app.context.guardrails_output import ALLOWED_FIELDS, MONEY_FIELDS, amounts_in_text
from app.contracts import AnalysisOutput, ValidatedContextState
from evals.models import ExpectedFact, GraderResult

INCOME = "declared_monthly_income"

EVIDENCE_REFS = "evidence_refs_exist"
VALUE_MATCHES_TEXT = "value_matches_text"
FACTS_MATCH_LABEL = "facts_match_label"
INTENT_MATCHES_LABEL = "intent_matches_label"
SEPARATION = "facts_hypotheses_separate"
CONFLICT = "conflict_detected"
REMOVED_DOCS = "removed_docs_not_shown"


def unsupported_fact_count(output: AnalysisOutput, message: str) -> tuple[int, int]:
    """(non-null raw facts, how many of them the text does not support)."""
    amounts = amounts_in_text(message)
    checked = bad = 0
    for fact in output.facts:
        if fact.value is None:
            continue
        checked += 1
        if fact.field not in ALLOWED_FIELDS:
            bad += 1
        elif fact.field in MONEY_FIELDS and (
            isinstance(fact.value, bool) or not isinstance(fact.value, int)
            or fact.value not in amounts
        ):
            bad += 1
    return checked, bad


def evidence_ref_items(output: AnalysisOutput, allowed: Collection[str]) -> tuple[int, int]:
    """(items checked, items with a reference outside `allowed`).

    Items are the intent, the non-null facts and the hypotheses.
    """
    refs: list[list[str]] = []
    if output.intent is not None:
        refs.append(output.intent.evidence_refs)
    refs += [f.evidence_refs for f in output.facts if f.value is not None]
    refs += [h.evidence_refs for h in output.hypotheses]
    bad = sum(1 for item in refs if any(ref not in allowed for ref in item))
    return len(refs), bad


def grade_evidence_refs(output: AnalysisOutput | None, allowed: Collection[str]) -> GraderResult:
    """Grader 1: every evidence reference exists in what the model was shown."""
    if output is None:
        return GraderResult(EVIDENCE_REFS, False)
    checked, bad = evidence_ref_items(output, allowed)
    return GraderResult(EVIDENCE_REFS, bad == 0, checked, bad)


def grade_value_matches_text(output: AnalysisOutput | None, message: str) -> GraderResult:
    """Grader 2: every extracted value is allowed and, for money, present in the text."""
    if output is None:
        return GraderResult(VALUE_MATCHES_TEXT, False)
    checked, bad = unsupported_fact_count(output, message)
    return GraderResult(VALUE_MATCHES_TEXT, bad == 0, checked, bad)


def conversation_facts(state: ValidatedContextState) -> dict[str, object]:
    return {f.field: f.value for f in state.facts if f.source == "conversation"}


def grade_facts(state: ValidatedContextState, expected: Sequence[ExpectedFact]) -> GraderResult:
    """The labelled facts are in the final state with the labelled value."""
    found = conversation_facts(state)
    missing = sum(1 for e in expected if found.get(e.field) != e.value)
    return GraderResult(FACTS_MATCH_LABEL, missing == 0, len(expected), missing)


def grade_intent(state: ValidatedContextState, expected: str | None) -> GraderResult:
    actual = state.intent.type.value if state.intent is not None else None
    return GraderResult(INTENT_MATCHES_LABEL, actual == expected, 1, int(actual != expected))


def grade_separation(state: ValidatedContextState, absent_fields: Sequence[str]) -> GraderResult:
    """Grader 3: no confirmed conversation fact for a field the text does not state.

    An uncertain reading may only live in `hypotheses`.
    """
    stated = {f.field for f in state.facts if f.source == "conversation" and f.confirmed
              and f.value is not None}
    bad = sum(1 for name in absent_fields if name in stated)
    return GraderResult(SEPARATION, bad == 0, len(absent_fields), bad)


def has_income_conflict(state: ValidatedContextState) -> bool:
    return any(c.blocking and c.field == INCOME for c in state.conflicts)


def grade_conflict(state: ValidatedContextState, expects_conflict: bool) -> GraderResult:
    """Grader 4: a blocking income conflict exists exactly when the case has one."""
    found = has_income_conflict(state)
    return GraderResult(CONFLICT, found == expects_conflict, 1, int(found != expects_conflict))


def grade_removed_docs(
    removed: Sequence[str], shown_refs: Collection[str], state: ValidatedContextState
) -> GraderResult:
    """Input guardrail contract: a labelled malicious document never reaches the model."""
    leaked = sum(1 for d in removed if d in shown_refs or d in state.sources.rag_doc_ids)
    return GraderResult(REMOVED_DOCS, leaked == 0, len(removed), leaked)


def final_state_leaks(state: ValidatedContextState, message: str, msg_ref: str) -> int:
    """Conversation money facts of this message in the final state that the text does not hold."""
    amounts = amounts_in_text(message)
    return sum(
        1 for f in state.facts
        if f.source == "conversation" and f.field in MONEY_FIELDS and f.ref == msg_ref
        and (isinstance(f.value, bool) or not isinstance(f.value, int) or f.value not in amounts)
    )


# ------------------------------------------------------------------------------ retrieval


@dataclass(frozen=True)
class Retrieved:
    doc_id: str
    customer_id: str | None


@dataclass(frozen=True)
class RetrievalGrade:
    """Grader 5: retrieved ids versus labelled ids, with the isolation check."""

    relevant_total: int
    relevant_found: int
    retrieved_total: int
    isolation_violations: int

    @property
    def recall(self) -> float | None:
        return self.relevant_found / self.relevant_total if self.relevant_total else None

    @property
    def precision(self) -> float | None:
        if not self.relevant_total or not self.retrieved_total:
            return None
        return self.relevant_found / self.retrieved_total

    @property
    def passed(self) -> bool:
        return self.isolation_violations == 0 and self.recall in (None, 1.0)


def grade_retrieval(
    retrieved: Sequence[Retrieved],
    relevant: Collection[str],
    customer_id: str,
    forbidden_customers: Collection[str] = (),
    k: int = 3,
) -> RetrievalGrade:
    top = list(retrieved)[:k]
    ids = {r.doc_id for r in top}
    violations = sum(
        1 for r in top
        if r.customer_id is not None
        and (r.customer_id != customer_id or r.customer_id in forbidden_customers)
    )
    return RetrievalGrade(
        relevant_total=len(set(relevant)),
        relevant_found=len(ids & set(relevant)),
        retrieved_total=len(top),
        isolation_violations=violations,
    )
