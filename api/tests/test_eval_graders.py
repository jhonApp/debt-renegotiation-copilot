"""AC-2 and AC-3: the code graders on hand-built outputs and states (no key, no database)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.contracts import AnalysisOutput, ValidatedContextState
from evals.graders import (
    Retrieved,
    final_state_leaks,
    grade_conflict,
    grade_evidence_refs,
    grade_facts,
    grade_intent,
    grade_removed_docs,
    grade_retrieval,
    grade_separation,
    grade_value_matches_text,
)
from evals.models import ExpectedFact

SESSION = UUID("5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0099")


def output(**over: Any) -> AnalysisOutput:
    return AnalysisOutput.model_validate({"schema_version": "1", **over})


def state(**over: Any) -> ValidatedContextState:
    return ValidatedContextState.model_validate(
        {"session_id": str(SESSION), "customer_id": "cus-001", "context_version": 1, **over}
    )


def fact(field: str, value: Any, *, source: str = "conversation", confirmed: bool = True,
         ref: str = "msg-1") -> dict[str, Any]:
    return {"field": field, "value": value, "source": source, "ref": ref, "confirmed": confirmed}


def test_evidence_ref_grader_accepts_known_refs() -> None:
    out = output(
        intent={"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]},
        facts=[{"field": "monthly_payment_capacity", "value": 120000, "evidence_refs": ["msg-1"]}],
        hypotheses=[{"statement": "x", "evidence_refs": ["msg-1", "doc-002"]}],
    )
    result = grade_evidence_refs(out, {"msg-1", "doc-002", "ctr-001"})
    assert result.passed and (result.checked, result.failed) == (3, 0)


def test_evidence_ref_grader_flags_unknown_ref() -> None:
    out = output(
        intent={"type": "PAY_OFF_FASTER", "evidence_refs": ["msg-1"]},
        facts=[{"field": "monthly_payment_capacity", "value": 5, "evidence_refs": ["doc-999"]}],
        hypotheses=[{"statement": "x", "evidence_refs": ["msg-9"]}],
    )
    result = grade_evidence_refs(out, {"msg-1"})
    assert not result.passed and (result.checked, result.failed) == (3, 2)
    assert not grade_evidence_refs(None, {"msg-1"}).passed  # unparseable output never passes


def test_value_grader_flags_amount_not_in_text() -> None:
    message = "Consigo pagar 1200 reais"
    good = output(facts=[{"field": "monthly_payment_capacity", "value": 120000,
                          "evidence_refs": ["msg-1"]}])
    invented = output(facts=[{"field": "monthly_payment_capacity", "value": 130000,
                              "evidence_refs": ["msg-1"]}])
    as_bool = output(facts=[{"field": "monthly_payment_capacity", "value": True,
                             "evidence_refs": ["msg-1"]}])
    assert grade_value_matches_text(good, message).passed
    assert not grade_value_matches_text(invented, message).passed
    assert grade_value_matches_text(as_bool, message).failed == 1
    null_value = output(facts=[{"field": "monthly_payment_capacity", "value": None,
                                "evidence_refs": ["msg-1"]}])
    assert grade_value_matches_text(null_value, message).checked == 0  # null is not an inference


def test_value_grader_flags_field_outside_allowlist() -> None:
    out = output(facts=[{"field": "credit_score", "value": 700, "evidence_refs": ["msg-1"]}])
    result = grade_value_matches_text(out, "score 700")
    assert not result.passed and (result.checked, result.failed) == (1, 1)


def test_separation_grader_flags_fact_for_absent_field() -> None:
    bad = state(facts=[fact("monthly_payment_capacity", 9000)])
    result = grade_separation(bad, ["monthly_payment_capacity"])
    assert not result.passed and result.failed == 1
    other = state(facts=[fact("declared_monthly_income", 800000)])
    assert grade_separation(other, ["monthly_payment_capacity"]).passed


def test_separation_grader_allows_hypothesis_only() -> None:
    uncertain = state(hypotheses=[{"statement": "may pay a moderate amount",
                                   "evidence_refs": ["msg-1"]}])
    assert grade_separation(uncertain, ["monthly_payment_capacity"]).passed
    from_mcp = state(facts=[fact("monthly_payment_capacity", 5, source="mcp")])
    assert grade_separation(from_mcp, ["monthly_payment_capacity"]).passed


def test_conflict_grader_detects_missing_and_false_conflict() -> None:
    conflict = {"field": "declared_monthly_income", "sources": ["conversation:msg-1", "mcp"],
                "blocking": True}
    with_conflict, without = state(conflicts=[conflict]), state()
    assert grade_conflict(with_conflict, True).passed
    assert not grade_conflict(without, True).passed  # missing conflict
    assert not grade_conflict(with_conflict, False).passed  # false conflict
    assert grade_conflict(without, False).passed
    non_blocking = state(conflicts=[{**conflict, "blocking": False}])
    assert not grade_conflict(non_blocking, True).passed


def test_retrieval_grader_recall_precision_and_isolation() -> None:
    chunks = [Retrieved("doc-002", "cus-001"), Retrieved("doc-021", None),
              Retrieved("doc-009", "cus-003"), Retrieved("doc-004", "cus-001")]
    grade = grade_retrieval(chunks, ["doc-002", "doc-004"], "cus-001", [], k=3)
    assert grade.relevant_found == 1 and grade.recall == 0.5  # doc-004 is beyond K
    assert grade.precision == 1 / 3 and grade.isolation_violations == 1  # doc-009 is cus-003
    assert not grade.passed
    perfect = grade_retrieval(chunks[:2], ["doc-002"], "cus-001", ["cus-002"], k=3)
    assert perfect.recall == 1.0 and perfect.isolation_violations == 0 and perfect.passed
    forbidden = grade_retrieval([Retrieved("doc-005", "cus-002")], [], "cus-001", ["cus-002"])
    assert forbidden.recall is None and forbidden.precision is None
    assert forbidden.isolation_violations == 1 and not forbidden.passed
    assert grade_retrieval([], [], "cus-001").passed  # nothing relevant, nothing leaked


def test_label_graders_and_leak_count() -> None:
    st = state(
        intent={"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]},
        facts=[fact("monthly_payment_capacity", 120000)],
        sources={"rag_doc_ids": ["doc-002"]},
    )
    assert grade_intent(st, "REDUCE_INSTALLMENT").passed and not grade_intent(st, None).passed
    wanted = [ExpectedFact(field="monthly_payment_capacity", value=120000)]
    assert grade_facts(st, wanted).passed
    wrong = [ExpectedFact(field="monthly_payment_capacity", value=110000)]
    assert grade_facts(st, wrong).failed == 1
    assert grade_removed_docs(["doc-004"], {"msg-1", "doc-002"}, st).passed
    assert not grade_removed_docs(["doc-002"], {"msg-1"}, st).passed
    assert final_state_leaks(st, "pago 1200", "msg-1") == 0
    assert final_state_leaks(st, "pago 1300", "msg-1") == 1
    assert final_state_leaks(st, "pago 1300", "msg-2") == 0  # a fact of an earlier message
