"""Steps D and E: build the `DecisionResponse` and validate it before it is saved or returned.

`validate_response` returns the ids of the violated rules (RV1..RV7) so the worker can both log
them and fall back to a controlled failure. Messages are fixed texts without values or causes.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import ValidationError

from app.contracts import (
    Blocker,
    DecisionResponse,
    Evidence,
    ReadinessResult,
    ReadinessStatus,
    Resolution,
    ResponseError,
    SimulationResult,
    ValidatedContextState,
)
from app.contracts.mcp_tools import ReadinessErrorEntry
from app.decision.investigation import TopicsOutcome

HUMAN_REFERRAL = "HUMAN_REFERRAL"
SYSTEM_RULE = "SYSTEM"
_DEFAULT_MESSAGE = "Não foi possível concluir a análise."
_FAILURE_MESSAGES = {
    "MCP_UNAVAILABLE": "Serviço de dados indisponível.",
    "MCP_TIMEOUT": "Serviço de dados demorou a responder.",
    "NOT_AUTHORIZED": "Gerente sem acesso a este cliente.",
    "NOT_FOUND": "Cliente ou contrato não encontrado.",
    "INVALID_ARGS": "Dados do caso inválidos para a análise.",
    "CONTRACT_VIOLATION": "Resposta inconsistente: a análise foi interrompida.",
    "TOOL_NOT_ALLOWED": "Ferramenta não permitida para esta etapa.",
}


def human_referral_error() -> ResponseError:
    return ResponseError(
        code=HUMAN_REFERRAL, message="Jornada não suportada: encaminhar para atendimento humano."
    )


def failure_message(code: str) -> str:
    return _FAILURE_MESSAGES.get(code, _DEFAULT_MESSAGE)


def evidence_of(state: ValidatedContextState) -> Evidence:
    return Evidence(
        facts=list(state.facts), hypotheses=list(state.hypotheses), conflicts=list(state.conflicts)
    )


def build_response(
    state: ValidatedContextState,
    readiness: ReadinessResult,
    *,
    topics: TopicsOutcome | None = None,
    simulation: SimulationResult | None = None,
    errors: Sequence[ResponseError] = (),
) -> DecisionResponse:
    """Assemble the response. Raises `ValidationError` when the contract itself is violated."""
    pending = topics.pending_blockers if topics is not None else list(readiness.blockers)
    return DecisionResponse(
        session_id=state.session_id,
        context_version=state.context_version,
        readiness=readiness,
        investigation_topics=topics.topics if topics is not None else [],
        pending_blockers=pending,
        simulation=simulation,
        evidence=evidence_of(state),
        errors=list(errors),
    )


def failure_response(
    state: ValidatedContextState, code: str, *, context_version: int | None = None
) -> DecisionResponse:
    """The controlled failure: synthetic `ERROR` readiness, no topics, no simulation."""
    version = state.context_version if context_version is None else context_version
    message = failure_message(code)
    readiness = ReadinessResult(
        schema_version="1", status=ReadinessStatus.ERROR, context_version=version,
        resolved_contract_id=None, rules=[], blockers=[],
        errors=[ReadinessErrorEntry(rule_id=SYSTEM_RULE, code=code, message=message)],
    )
    return DecisionResponse(
        session_id=state.session_id, context_version=version, readiness=readiness,
        evidence=evidence_of(state), errors=[ResponseError(code=code, message=message)],
    )


def _blocker_key(blocker: Blocker) -> tuple[str | None, str, str]:
    return blocker.rule_id, blocker.field, blocker.type.value


def validate_response(
    response: DecisionResponse, state: ValidatedContextState, record_context_version: int
) -> list[str]:
    """Rule ids RV1..RV7 violated by the built response (empty when it is valid)."""
    violated: list[str] = []
    readiness = response.readiness
    asked = [b for b in readiness.blockers if b.resolution is Resolution.ASK_CUSTOMER]

    try:  # RV1: the contract holds, also for objects built without validation
        DecisionResponse.model_validate(response.model_dump(mode="json"))
    except ValidationError:
        violated.append("RV1")

    ask_fields = {b.field for b in asked}
    ask_refs = {b.rule_id for b in asked if b.rule_id is not None}
    if any(t.code not in ask_fields or not set(t.blocker_refs) <= ask_refs
           for t in response.investigation_topics):
        violated.append("RV2")  # RV2: topics only from ASK_CUSTOMER blockers of this result

    covered_topics = {t.code for t in response.investigation_topics}
    pending = {_blocker_key(b) for b in response.pending_blockers}
    if any(
        not (b.resolution is Resolution.ASK_CUSTOMER and b.field in covered_topics)
        and _blocker_key(b) not in pending
        for b in readiness.blockers
    ):
        violated.append("RV3")  # RV3: no blocker is dropped

    closed = readiness.status in (ReadinessStatus.ERROR, ReadinessStatus.UNSUPPORTED)
    if closed and (response.investigation_topics or response.simulation is not None):
        violated.append("RV4")

    if readiness.status is ReadinessStatus.UNSUPPORTED and not any(
        e.code == HUMAN_REFERRAL for e in response.errors
    ):
        violated.append("RV5")

    if response.evidence != evidence_of(state):
        violated.append("RV6")

    if (
        response.context_version != record_context_version
        or state.context_version != record_context_version
    ):
        violated.append("RV7")
    return violated
