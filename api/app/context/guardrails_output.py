"""Step 8, Output Guardrails (T1, T5, T7): the model output is untrusted until every check passes.

All-or-nothing per attempt: schema, field allowlist, money values present in the message text,
objective and intent grounded in the message, evidence references, contract ids from MCP.
Error codes are constants, never values or text.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation

from app.context.analyzer import AnalyzerResult
from app.context.guardrails_input import normalize
from app.context.models import GuardedInput, GuardrailVerdict
from app.contracts import AnalysisFact, Objective
from app.contracts.common import MAX_CENTS
from app.observability import EventContext, Observer, make_event

ALLOWED_FIELDS = frozenset({
    "monthly_payment_capacity", "declared_monthly_income", "renegotiation_objective", "contract_id",
})
MONEY_FIELDS = frozenset({"monthly_payment_capacity", "declared_monthly_income"})

SCHEMA_INVALID = "SCHEMA_INVALID"
FIELD_NOT_ALLOWED = "FIELD_NOT_ALLOWED"
VALUE_NOT_IN_TEXT = "VALUE_NOT_IN_TEXT"
INVALID_VALUE = "INVALID_VALUE"
EVIDENCE_REF_UNKNOWN = "EVIDENCE_REF_UNKNOWN"
EVIDENCE_REF_MISSING = "EVIDENCE_REF_MISSING"
CONTRACT_NOT_IN_MCP = "CONTRACT_NOT_IN_MCP"

_NUMBER = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d+)?)(\s*(?:mil|k)\b)?"
)


def amounts_in_text(text: str) -> set[int]:
    """Every number of the text as cents: `1.200,00`, `1200`, `R$ 1.200`, `1200,50`, `1,2 mil`."""
    found: set[int] = set()
    for match in _NUMBER.finditer(normalize(text)):
        raw = match.group(1)
        if "." in raw and re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", raw):
            raw = raw.replace(".", "")
        raw = raw.replace(",", ".")
        try:
            reais = Decimal(raw)
        except InvalidOperation:
            continue
        if match.group(2):
            reais *= 1000
        cents = reais * 100
        if cents == cents.to_integral_value():
            found.add(int(cents))
    return found


def evaluate_output(
    result: AnalyzerResult, guarded: GuardedInput, contract_ids: frozenset[str]
) -> GuardrailVerdict:
    """Check one attempt. On success the verdict carries the output without null-valued facts."""
    output = result.output
    if output is None:
        return GuardrailVerdict(
            accepted=False, output=None, error_codes=[SCHEMA_INVALID], schema_valid=False
        )
    valid_refs = {guarded.msg_ref, *guarded.kept_doc_ids}
    amounts = amounts_in_text(guarded.message_text)
    codes: set[str] = set()
    bad_refs = disallowed = unsupported = 0

    def check_refs(refs: Iterable[str], needs_message: bool = False) -> None:
        nonlocal bad_refs
        listed = list(refs)
        unknown = sum(1 for r in listed if r not in valid_refs)
        if unknown:
            bad_refs += unknown
            codes.add(EVIDENCE_REF_UNKNOWN)
        if needs_message and guarded.msg_ref not in listed:
            bad_refs += 1
            codes.add(EVIDENCE_REF_MISSING)

    kept: list[AnalysisFact] = []
    if output.intent is not None:
        check_refs(output.intent.evidence_refs, needs_message=True)
    for fact in output.facts:
        if fact.field not in ALLOWED_FIELDS:
            disallowed += 1
            codes.add(FIELD_NOT_ALLOWED)
            continue
        check_refs(fact.evidence_refs, needs_message=fact.field == "renegotiation_objective")
        if fact.value is None:
            continue  # the text does not contain it: ignored, not an error
        if fact.field in MONEY_FIELDS:
            value = fact.value
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_CENTS:
                unsupported += 1
                codes.add(INVALID_VALUE)
                continue
            if value not in amounts:
                unsupported += 1
                codes.add(VALUE_NOT_IN_TEXT)
                continue
        elif fact.field == "renegotiation_objective":
            if not isinstance(fact.value, str) or fact.value not in {o.value for o in Objective}:
                codes.add(INVALID_VALUE)
                continue
        elif fact.field == "contract_id" and fact.value not in contract_ids:
            codes.add(CONTRACT_NOT_IN_MCP)
            continue
        kept.append(fact)
    for hypothesis in output.hypotheses:
        check_refs(hypothesis.evidence_refs)

    counts = (bad_refs, unsupported, disallowed, len(output.conflicts))
    if codes:
        return GuardrailVerdict(False, None, sorted(codes), True, *counts)
    clean = output.model_copy(update={"facts": kept, "conflicts": []})
    return GuardrailVerdict(True, clean, [], True, *counts)


def emit_output_event(
    observer: Observer, ctx: EventContext, verdict: GuardrailVerdict, retry_used: bool
) -> None:
    accepted = verdict.accepted
    observer.emit(
        make_event(
            ctx, "guardrail.output", "guardrail_output", "ok" if accepted else "error",
            schema_valid=verdict.schema_valid,
            invalid_evidence_refs=verdict.invalid_evidence_refs,
            unsupported_financial_values=verdict.unsupported_financial_values,
            disallowed_fields=verdict.disallowed_fields,
            llm_conflicts_ignored=verdict.llm_conflicts_ignored,
            retry_used=retry_used, outcome="accepted" if accepted else "fallback",
        )
    )

