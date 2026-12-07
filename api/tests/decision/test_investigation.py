from app.contracts import Blocker, BlockerType, Resolution
from app.decision.investigation import TOPIC_CATALOG, Variant, build_topics


def blocker(
    field: str, rule: str | None = "R5", *, type_: BlockerType = BlockerType.MISSING_FIELD,
    resolution: Resolution = Resolution.ASK_CUSTOMER, detail: str | None = "MISSING",
) -> Blocker:
    return Blocker(rule_id=rule, field=field, type=type_, resolution=resolution, detail=detail)


def test_missing_capacity_gives_capacity_topic_with_question() -> None:
    outcome = build_topics([blocker("monthly_payment_capacity")])
    (topic,) = outcome.topics
    assert topic.code == "monthly_payment_capacity" and topic.blocker_refs == ["R5"]
    assert topic.title == "Capacidade mensal de pagamento"
    assert topic.question == "Quanto o cliente consegue pagar por mês, sem apertar o orçamento?"
    assert outcome.pending_blockers == [] and outcome.unknown_blockers == 0


def test_income_contradiction_topic() -> None:
    outcome = build_topics([
        blocker("declared_monthly_income", type_=BlockerType.CONTRADICTION, detail=None)
    ])
    (topic,) = outcome.topics
    assert topic.title == "Renda mensal declarada" and topic.question.endswith("?")
    assert topic == build_topics([
        blocker("declared_monthly_income", type_=BlockerType.CONTRADICTION)
    ]).topics[0]


def test_unconfirmed_variant_uses_confirmation_question() -> None:
    missing = build_topics([blocker("renegotiation_objective")]).topics[0]
    unconfirmed = build_topics([blocker("renegotiation_objective", detail="UNCONFIRMED")]).topics[0]
    assert unconfirmed.question != missing.question
    assert "confirma" in unconfirmed.question


def test_only_ask_customer_become_topics_others_preserved() -> None:
    refresh = blocker("balance", "R2", type_=BlockerType.STALE_DATA,
                      resolution=Resolution.REFRESH_SYSTEM, detail=None)
    review = blocker("journey", "R1", type_=BlockerType.UNKNOWN,
                     resolution=Resolution.HUMAN_REVIEW, detail=None)
    ask = blocker("monthly_payment_capacity")
    outcome = build_topics([refresh, ask, review])
    assert [t.code for t in outcome.topics] == ["monthly_payment_capacity"]
    assert outcome.pending_blockers == [refresh, review]  # untouched, same order


def test_topics_are_deduplicated_and_merge_blocker_refs() -> None:
    outcome = build_topics([
        blocker("monthly_payment_capacity", "R5"),
        blocker("monthly_payment_capacity", "R7", detail="UNCONFIRMED"),
        blocker("monthly_payment_capacity", "R5"),
    ])
    (topic,) = outcome.topics
    assert topic.blocker_refs == ["R5", "R7"] and outcome.duplicates_removed == 2


def test_unknown_ask_customer_blocker_becomes_human_review() -> None:
    odd = blocker("shoe_size")
    outcome = build_topics([odd])
    assert outcome.topics == [] and outcome.unknown_blockers == 1
    assert outcome.pending_blockers == [odd.model_copy(update={"resolution": Resolution.HUMAN_REVIEW})]


def test_no_blocker_is_dropped() -> None:
    blockers = [blocker("monthly_payment_capacity"), blocker("shoe_size", "R9"),
                blocker("balance", "R2", resolution=Resolution.REFRESH_SYSTEM)]
    outcome = build_topics(blockers)
    refs = {r for t in outcome.topics for r in t.blocker_refs}
    assert refs | {b.rule_id for b in outcome.pending_blockers} == {"R5", "R9", "R2"}


def test_catalog_entries_are_complete() -> None:
    assert {f for f, _ in TOPIC_CATALOG} == {
        "monthly_payment_capacity", "renegotiation_objective", "declared_monthly_income",
        "contract_id",
    }
    for (field, variant), template in TOPIC_CATALOG.items():
        assert isinstance(variant, Variant) and field
        assert template.title.strip() and template.description.strip()
        assert template.question.strip().endswith("?")


def test_output_is_deterministic_and_ordered() -> None:
    blockers = [blocker("renegotiation_objective", "R4"), blocker("contract_id", "R3"),
                blocker("monthly_payment_capacity", "R5")]
    first = build_topics(blockers)
    assert first == build_topics(list(blockers))
    assert [t.code for t in first.topics] == [
        "renegotiation_objective", "contract_id", "monthly_payment_capacity"
    ]
