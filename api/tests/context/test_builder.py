from app.context.builder import build_context, rag_query
from app.rag.service import MAX_QUERY_CHARS
from tests.context.states import NOW, chunk, customer_context, search_result


def test_mcp_facts_have_source_mcp_and_as_of() -> None:
    response = customer_context("cus-001", contracts=2)
    bundle = build_context("msg-1", "oi", response, search_result())
    by_field = {f.field: f for f in bundle.mcp_facts}
    assert set(by_field) == {
        "declared_monthly_income", "conditions_version", "balance:ctr-001", "balance:ctr-001-x1",
    }
    assert all(f.source == "mcp" and f.confirmed for f in bundle.mcp_facts)
    income = by_field["declared_monthly_income"]
    assert income.value == 500000 and income.as_of == response.customer.income_as_of
    assert income.ref is None
    version = by_field["conditions_version"]
    assert version.value == "v1" and version.as_of == NOW
    balance = by_field["balance:ctr-001"]
    assert balance.value == 1800000 and balance.ref == "ctr-001"
    assert balance.as_of == response.contracts[0].balance_as_of
    assert bundle.contract_ids == {"ctr-001", "ctr-001-x1"} and bundle.mcp_ok


def test_blocks_for_message_and_chunks() -> None:
    result = search_result(chunk("doc-1", "baixo", 0.2), chunk("doc-2", "alto", 0.9))
    bundle = build_context("msg-3", "mensagem", customer_context(), result)
    assert [(b.kind, b.ref) for b in bundle.blocks] == [
        ("message", "msg-3"), ("document", "doc-2"), ("document", "doc-1"),
    ]
    assert bundle.blocks[0].text == "mensagem" and bundle.blocks[1].text == "alto"


def test_mcp_failure_gives_no_facts_and_no_contract_ids() -> None:
    bundle = build_context("msg-1", "oi", None, search_result(chunk("doc-1", "x")))
    assert bundle.mcp_facts == [] and bundle.contract_ids == frozenset() and not bundle.mcp_ok
    assert len(bundle.blocks) == 2


def test_rag_query_is_cut_to_max_query_chars() -> None:
    long = "a" * 4000
    assert rag_query(long) == "a" * MAX_QUERY_CHARS and MAX_QUERY_CHARS == 2000
    assert rag_query("curta") == "curta"
