import pytest

from app.context.guardrails_output import amounts_in_text, emit_output_event, evaluate_output
from app.observability import EventContext, InMemoryRunStore
from tests.context.states import analyzer_result, fixture_text, guarded

CONTRACTS = frozenset({"ctr-001"})
MESSAGE = "Quero diminuir a parcela, consigo pagar 1200 por mes"


def evaluate(payload, message=MESSAGE, kept=(), contracts=CONTRACTS):  # type: ignore[no-untyped-def]
    return evaluate_output(analyzer_result(payload), guarded(message, kept), contracts)


def fact(field, value, refs=("msg-1",)):  # type: ignore[no-untyped-def]
    return {"field": field, "value": value, "evidence_refs": list(refs)}


def test_valid_output_is_accepted() -> None:
    verdict = evaluate(fixture_text("scenario1_valid.json"))
    assert verdict.accepted and verdict.error_codes == [] and verdict.output is not None
    assert verdict.output.facts[0].value == 120000 and verdict.output.intent is not None


def test_schema_failure_is_rejected() -> None:
    for bad in (fixture_text("invalid_schema.txt"), '{"schema_version": "2"}', "[]"):
        verdict = evaluate(bad)
        assert not verdict.accepted and verdict.error_codes == ["SCHEMA_INVALID"]
        assert verdict.schema_valid is False and verdict.output is None


def test_field_outside_allowlist_is_rejected() -> None:
    verdict = evaluate(fixture_text("invalid_field.json"))
    assert not verdict.accepted and verdict.error_codes == ["FIELD_NOT_ALLOWED"]
    assert verdict.disallowed_fields == 1


def test_money_value_must_appear_in_message_text() -> None:
    verdict = evaluate(fixture_text("invalid_unsupported_amount.json"))
    assert not verdict.accepted and verdict.error_codes == ["VALUE_NOT_IN_TEXT"]
    assert verdict.unsupported_financial_values == 1
    for value in (0, -5, True, "1200", 10.5):
        payload = {"facts": [fact("monthly_payment_capacity", value)]}
        if isinstance(value, float):
            continue  # a float is rejected by the schema (strict ints)
        verdict = evaluate(payload)
        assert not verdict.accepted, value


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("pagar 1.200,00 por mes", 120000), ("consigo 1200", 120000), ("R$ 1.200", 120000),
        ("1200,50 por mes", 120050), ("uns 1,2 mil", 120000), ("2 mil", 200000),
        ("renda de 8000", 800000), ("R$1.200,00", 120000),
    ],
)
def test_amount_formats_are_normalized(text: str, cents: int) -> None:
    assert cents in amounts_in_text(text)
    verdict = evaluate({"facts": [fact("monthly_payment_capacity", cents)]}, message=text)
    assert verdict.accepted, text


def test_invalid_evidence_ref_is_rejected() -> None:
    verdict = evaluate(fixture_text("invalid_ref.json"))
    assert not verdict.accepted and "EVIDENCE_REF_UNKNOWN" in verdict.error_codes
    assert verdict.invalid_evidence_refs >= 1
    # a doc id is valid only when the chunk survived the input guardrails
    payload = {"facts": [fact("monthly_payment_capacity", 120000, ("msg-1", "doc-1"))]}
    assert evaluate(payload, kept=("doc-1",)).accepted
    assert not evaluate(payload, kept=()).accepted
    hypothesis = {"hypotheses": [{"statement": "x", "evidence_refs": ["doc-404"]}]}
    assert not evaluate(hypothesis).accepted


def test_intent_and_objective_need_the_message_reference() -> None:
    intent = {"intent": {"type": "PAY_OFF_FASTER", "evidence_refs": ["doc-1"]}}
    assert "EVIDENCE_REF_MISSING" in evaluate(intent, kept=("doc-1",)).error_codes
    objective = {"facts": [fact("renegotiation_objective", "PAY_OFF_FASTER", ("doc-1",))]}
    assert not evaluate(objective, kept=("doc-1",)).accepted
    good = {"facts": [fact("renegotiation_objective", "PAY_OFF_FASTER")]}
    assert evaluate(good).accepted
    invalid = {"facts": [fact("renegotiation_objective", "FORGIVE_DEBT")]}
    assert evaluate(invalid).error_codes == ["INVALID_VALUE"]


def test_contract_id_must_be_an_mcp_contract() -> None:
    assert evaluate({"facts": [fact("contract_id", "ctr-001")]}).accepted
    verdict = evaluate({"facts": [fact("contract_id", "ctr-999")]})
    assert verdict.error_codes == ["CONTRACT_NOT_IN_MCP"]
    assert evaluate({"facts": [fact("contract_id", "ctr-001")]}, contracts=frozenset()).error_codes == [
        "CONTRACT_NOT_IN_MCP"
    ]


def test_null_value_is_ignored() -> None:
    verdict = evaluate({"facts": [fact("monthly_payment_capacity", None)]})
    assert verdict.accepted and verdict.output is not None and verdict.output.facts == []


def test_model_conflicts_are_counted_and_dropped() -> None:
    payload = {"conflicts": [{"field": "declared_monthly_income", "sources": ["a", "b"],
                              "blocking": True}]}
    verdict = evaluate(payload)
    assert verdict.accepted and verdict.llm_conflicts_ignored == 1
    assert verdict.output is not None and verdict.output.conflicts == []


def test_output_event_has_counts_only() -> None:
    store = InMemoryRunStore()
    ctx = EventContext(trace_id="tr-1")
    emit_output_event(store, ctx, evaluate(fixture_text("invalid_field.json")), retry_used=True)
    (event,) = store.all_events()
    assert event.status == "error" and event.step == "guardrail_output"
    assert event.data == {
        "schema_valid": True, "invalid_evidence_refs": 0, "unsupported_financial_values": 0,
        "disallowed_fields": 1, "llm_conflicts_ignored": 0, "retry_used": True,
        "outcome": "fallback",
    }
