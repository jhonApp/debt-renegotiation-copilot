"""Step B: Investigation Topics from a static catalog (ADR-005). No LLM, no phrasing at run time.

Only `ASK_CUSTOMER` blockers become topics. Every other blocker is passed on untouched, and an
`ASK_CUSTOMER` blocker the catalog does not know becomes `HUMAN_REVIEW`: nothing is dropped.
The texts are user-facing and in Portuguese (PRD section 7); identifiers stay in English.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.contracts import Blocker, BlockerType, InvestigationTopic, Resolution


class Variant(StrEnum):
    MISSING = "MISSING"
    UNCONFIRMED = "UNCONFIRMED"
    CONTRADICTION = "CONTRADICTION"


@dataclass(frozen=True)
class TopicTemplate:
    title: str
    description: str
    question: str


_CAPACITY = "Capacidade mensal de pagamento"
_OBJECTIVE = "Objetivo da renegociação"

TOPIC_CATALOG: dict[tuple[str, Variant], TopicTemplate] = {
    ("monthly_payment_capacity", Variant.MISSING): TopicTemplate(
        _CAPACITY,
        "Valor que o cliente consegue pagar por mês sem comprometer o orçamento.",
        "Quanto o cliente consegue pagar por mês, sem apertar o orçamento?",
    ),
    ("monthly_payment_capacity", Variant.UNCONFIRMED): TopicTemplate(
        _CAPACITY,
        "A capacidade mensal foi mencionada, mas ainda não foi confirmada pelo cliente.",
        "O cliente confirma que consegue pagar esse valor por mês?",
    ),
    ("monthly_payment_capacity", Variant.CONTRADICTION): TopicTemplate(
        _CAPACITY,
        "A capacidade mensal informada na conversa diverge de outra informação.",
        "Há valores diferentes para a capacidade mensal. Qual valor o cliente consegue pagar?",
    ),
    ("renegotiation_objective", Variant.MISSING): TopicTemplate(
        _OBJECTIVE,
        "O que o cliente quer alcançar com a renegociação.",
        "O cliente prefere reduzir o valor da parcela ou quitar a dívida mais rápido?",
    ),
    ("renegotiation_objective", Variant.UNCONFIRMED): TopicTemplate(
        _OBJECTIVE,
        "O objetivo foi inferido da conversa, mas ainda não foi confirmado pelo cliente.",
        "O cliente confirma o objetivo da renegociação mencionado na conversa?",
    ),
    ("renegotiation_objective", Variant.CONTRADICTION): TopicTemplate(
        _OBJECTIVE,
        "A conversa traz objetivos diferentes para a renegociação.",
        "O cliente quer reduzir o valor da parcela ou quitar a dívida mais rápido?",
    ),
    ("declared_monthly_income", Variant.CONTRADICTION): TopicTemplate(
        "Renda mensal declarada",
        "A renda informada na conversa diverge da renda registrada no banco.",
        "A renda mensal informada difere da registrada. Qual é a renda mensal atual do cliente?",
    ),
    ("contract_id", Variant.MISSING): TopicTemplate(
        "Contrato a renegociar",
        "O cliente tem mais de um contrato e é preciso escolher qual renegociar.",
        "Qual contrato o cliente quer renegociar?",
    ),
}


@dataclass(frozen=True)
class TopicsOutcome:
    topics: list[InvestigationTopic]
    pending_blockers: list[Blocker]
    duplicates_removed: int
    unknown_blockers: int


def variant_of(blocker: Blocker) -> Variant:
    if blocker.type is BlockerType.CONTRADICTION:
        return Variant.CONTRADICTION
    if blocker.detail == Variant.UNCONFIRMED.value:
        return Variant.UNCONFIRMED
    return Variant.MISSING


def build_topics(blockers: list[Blocker]) -> TopicsOutcome:
    """Topics for `ASK_CUSTOMER` blockers (one per field), the rest preserved in order."""
    topics: dict[str, InvestigationTopic] = {}
    pending: list[Blocker] = []
    duplicates = 0
    unknown = 0
    for blocker in blockers:
        if blocker.resolution is not Resolution.ASK_CUSTOMER:
            pending.append(blocker)
            continue
        template = TOPIC_CATALOG.get((blocker.field, variant_of(blocker)))
        if template is None:
            unknown += 1
            pending.append(blocker.model_copy(update={"resolution": Resolution.HUMAN_REVIEW}))
            continue
        refs = [blocker.rule_id] if blocker.rule_id is not None else []
        existing = topics.get(blocker.field)
        if existing is None:
            topics[blocker.field] = InvestigationTopic(
                code=blocker.field, title=template.title, description=template.description,
                question=template.question, blocker_refs=refs,
            )
            continue
        duplicates += 1
        merged = existing.blocker_refs + [r for r in refs if r not in existing.blocker_refs]
        topics[blocker.field] = existing.model_copy(update={"blocker_refs": merged})
    return TopicsOutcome(list(topics.values()), pending, duplicates, unknown)
