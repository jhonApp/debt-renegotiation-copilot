from typing import Any

from app.context.builder import mcp_facts
from app.context.consolidate import ConsolidateInput, consolidate
from app.contracts import AnalysisOutput
from tests.context.states import (
    NOW,
    conversation_fact,
    customer_context,
    make_state,
)


def output(**parts: Any) -> AnalysisOutput:
    return AnalysisOutput.model_validate({"schema_version": "1", **parts})


def capacity(value: int = 120000) -> dict[str, Any]:
    return {"field": "monthly_payment_capacity", "value": value, "evidence_refs": ["msg-1"]}


def run(loaded=None, out=None, customer="cus-001", mcp=True, version=1, **over):  # type: ignore[no-untyped-def]
    response = customer_context(customer)
    return consolidate(ConsolidateInput(
        loaded=loaded or make_state(customer), context_version=version, msg_ref=f"msg-{version}",
        now=NOW, mcp_facts=mcp_facts(response) if mcp else [],
        mcp_retrieved_at=response.retrieved_at if mcp else None, output=out, **over,
    ))


def by_field(state, name, source=None):  # type: ignore[no-untyped-def]
    return [f for f in state.facts if f.field == name and (source is None or f.source == source)]


def test_accepted_fact_is_confirmed_with_msg_ref() -> None:
    state = run(out=output(facts=[capacity()]))
    (fact,) = by_field(state, "monthly_payment_capacity")
    assert (fact.value, fact.source, fact.ref, fact.confirmed, fact.as_of) == (
        120000, "conversation", "msg-1", True, NOW,
    )
    assert state.context_version == 1 and state.analysis_status == "OK"


def test_intent_writes_objective_fact() -> None:
    state = run(out=output(intent={"type": "PAY_OFF_FASTER", "evidence_refs": ["msg-1"]}))
    assert state.intent is not None and state.intent.type.value == "PAY_OFF_FASTER"
    (fact,) = by_field(state, "renegotiation_objective")
    assert (fact.value, fact.source, fact.ref, fact.confirmed) == (
        "PAY_OFF_FASTER", "conversation", "msg-1", True,
    )


def test_objective_fact_without_intent_derives_the_intent() -> None:
    fact = {"field": "renegotiation_objective", "value": "REDUCE_INSTALLMENT",
            "evidence_refs": ["msg-1"]}
    state = run(out=output(facts=[fact]))
    assert state.intent is not None and state.intent.type.value == "REDUCE_INSTALLMENT"
    assert len(by_field(state, "renegotiation_objective")) == 1


def test_new_value_replaces_old_value_of_same_field() -> None:
    loaded = make_state(
        facts=[conversation_fact("monthly_payment_capacity", 80000, "msg-1")], context_version=1
    )
    state = run(loaded, output(facts=[capacity(150000)]), version=2)
    (fact,) = by_field(state, "monthly_payment_capacity")
    assert fact.value == 150000 and fact.ref == "msg-2"


def test_run_without_intent_keeps_previous_intent() -> None:
    loaded = make_state(
        intent={"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]},
        facts=[conversation_fact("renegotiation_objective", "REDUCE_INSTALLMENT")],
        context_version=1,
    )
    state = run(loaded, output(facts=[]), version=2)
    assert state.intent is not None and state.intent.evidence_refs == ["msg-1"]
    assert by_field(state, "renegotiation_objective")[0].value == "REDUCE_INSTALLMENT"
    assert run(loaded, None, version=2).intent == loaded.intent


def test_hypotheses_stay_hypotheses_and_are_capped() -> None:
    many = [{"statement": f"h{i}" + "x" * 300, "evidence_refs": ["msg-1"]} for i in range(8)]
    many.append({"statement": "h0" + "x" * 300, "evidence_refs": ["msg-1"]})  # duplicate once cut
    state = run(out=output(hypotheses=many))
    assert len(state.hypotheses) == 5  # at most 5 per run
    assert all(len(h.statement) <= 200 for h in state.hypotheses)
    assert not [f for f in state.facts if f.source == "conversation"]
    old = make_state(hypotheses=[{"statement": f"old{i}", "evidence_refs": ["msg-1"]}
                                 for i in range(9)], context_version=1)
    merged = run(old, output(hypotheses=many[:5]), version=2)
    assert len(merged.hypotheses) == 10 and merged.hypotheses[0].statement.startswith("h0")


def test_sources_have_mcp_as_of_and_kept_doc_ids() -> None:
    state = run(out=output(), kept_doc_ids=["doc-1", "doc-2"])
    assert state.sources.mcp_as_of == customer_context().retrieved_at
    assert state.sources.rag_doc_ids == ["doc-1", "doc-2"]
    assert {f.field for f in state.facts} == {
        "declared_monthly_income", "conditions_version", "balance:ctr-001",
    }


def test_mcp_failure_keeps_previous_mcp_facts_conflicts_and_as_of() -> None:
    first = run(out=output(facts=[{"field": "declared_monthly_income", "value": 900000,
                                   "evidence_refs": ["msg-1"]}]))
    assert first.conflicts
    again = run(first, output(), mcp=False, version=2, status="FALLBACK")
    assert again.conflicts == first.conflicts and again.sources.mcp_as_of == first.sources.mcp_as_of
    assert by_field(again, "conditions_version", "mcp") == by_field(first, "conditions_version", "mcp")
    assert again.analysis_status == "FALLBACK"


def test_missing_capacity_creates_gap() -> None:
    state = run(out=output(intent={"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]}))
    assert [g.field for g in state.gaps] == ["monthly_payment_capacity"]
    assert [g.field for g in run(out=None).gaps] == [
        "renegotiation_objective", "monthly_payment_capacity",
    ]


def test_gaps_recomputed_after_capacity_arrives() -> None:
    first = run(out=output(intent={"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]}))
    second = run(first, output(facts=[capacity()]), version=2)
    assert second.gaps == []


def test_income_conflict_above_tolerance_is_blocking() -> None:
    income = {"field": "declared_monthly_income", "value": 800000, "evidence_refs": ["msg-1"]}
    state = run(out=output(facts=[income]), customer="cus-003")  # MCP income 400000
    (conflict,) = state.conflicts
    assert conflict.field == "declared_monthly_income" and conflict.blocking
    assert conflict.sources == ["conversation:msg-1", "mcp"]
    assert {f.source for f in by_field(state, "declared_monthly_income")} == {"conversation", "mcp"}


def test_income_within_tolerance_has_no_conflict() -> None:
    def said(value: int) -> AnalysisOutput:
        return output(facts=[{"field": "declared_monthly_income", "value": value,
                              "evidence_refs": ["msg-1"]}])

    assert run(out=said(540000)).conflicts == []  # +8% of 500000
    assert run(out=said(550000)).conflicts == []  # exactly 10%
    assert len(run(out=said(550001)).conflicts) == 1
    assert len(run(out=said(440000)).conflicts) == 1  # -12%
    assert run(out=said(540000), tolerance_pct=5.0).conflicts != []


def test_corrected_income_removes_conflict() -> None:
    wrong = output(facts=[{"field": "declared_monthly_income", "value": 800000,
                           "evidence_refs": ["msg-1"]}])
    first = run(out=wrong, customer="cus-003")
    assert first.conflicts
    fixed = output(facts=[{"field": "declared_monthly_income", "value": 400000,
                           "evidence_refs": ["msg-2"]}])
    second = run(first, fixed, customer="cus-003", version=2)
    assert second.conflicts == []


def test_model_conflicts_are_not_persisted() -> None:
    proposed = {"field": "declared_monthly_income", "sources": ["a", "b"], "blocking": True}
    assert run(out=output(conflicts=[proposed])).conflicts == []
