"""Step 4, Context Builder: MCP facts with source `mcp` and the untrusted blocks for the model."""

from __future__ import annotations

from app.context.models import ContextBundle, UntrustedBlock
from app.contracts import CustomerContextResponse, Fact
from app.rag.models import SearchResult
from app.rag.service import MAX_QUERY_CHARS


def rag_query(message: str) -> str:
    """The RAG query is the message cut to the limit of the search (the request allows 4000)."""
    return message[:MAX_QUERY_CHARS]


def mcp_facts(response: CustomerContextResponse) -> list[Fact]:
    """Official facts of one successful MCP call. `balance:<contract_id>` is ignored by RF-08."""

    def fact(field: str, value: str | int, as_of: object, ref: str | None = None) -> Fact:
        return Fact.model_validate({
            "field": field, "value": value, "source": "mcp", "as_of": as_of, "ref": ref,
            "confirmed": True,
        })

    facts = [
        fact("declared_monthly_income", response.customer.declared_monthly_income_cents,
             response.customer.income_as_of),
        fact("conditions_version", response.conditions.conditions_version, response.retrieved_at),
    ]
    for contract in response.contracts:
        facts.append(
            fact(f"balance:{contract.contract_id}", contract.balance_cents, contract.balance_as_of,
                 contract.contract_id)
        )
    return facts


def build_context(
    msg_ref: str,
    message: str,
    response: CustomerContextResponse | None,
    search: SearchResult | None,
    redact_extra: tuple[str, ...] = (),
) -> ContextBundle:
    """`response` is None when MCP failed: no facts and no contract ids then."""
    blocks = [UntrustedBlock("message", msg_ref, message)]
    if search is not None:
        ordered = sorted(search.chunks, key=lambda c: -c.score)
        blocks += [UntrustedBlock("document", c.doc_id, c.content, c.score) for c in ordered]
    if response is None:
        return ContextBundle(msg_ref, [], frozenset(), blocks, redact_extra, mcp_ok=False)
    terms = (response.customer.name, response.customer.customer_id, *redact_extra)
    return ContextBundle(
        msg_ref=msg_ref,
        mcp_facts=mcp_facts(response),
        contract_ids=frozenset(c.contract_id for c in response.contracts),
        blocks=blocks,
        redact_terms=tuple(t for t in terms if t),
        redact_doc_terms=tuple(sorted(c.contract_id for c in response.contracts)),
        mcp_ok=True,
    )
