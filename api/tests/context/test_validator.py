from app.context.validator import validate_context
from app.observability import EventContext, InMemoryRunStore
from tests.context.states import conversation_fact, customer_context, make_state

CTX = EventContext(trace_id="tr-1", session_id="s-1")


def run(state, response, store=None):  # type: ignore[no-untyped-def]
    return validate_context(state, response, 24, store if store is not None else InMemoryRunStore(), CTX)


def test_counts_missing_required_fields() -> None:
    assert run(make_state(), None).missing == 2
    only_capacity = make_state(facts=[conversation_fact("monthly_payment_capacity", 120000)])
    assert run(only_capacity, None).missing == 1
    unconfirmed = make_state(facts=[
        conversation_fact("monthly_payment_capacity", 1, confirmed=False),
        conversation_fact("renegotiation_objective", "REDUCE_INSTALLMENT"),
    ])
    assert run(unconfirmed, None).missing == 1
    full = make_state(facts=[
        conversation_fact("monthly_payment_capacity", 120000),
        conversation_fact("renegotiation_objective", "REDUCE_INSTALLMENT"),
    ])
    assert run(full, None).missing == 0


def test_counts_stale_balances_by_age() -> None:
    state = make_state()
    assert run(state, customer_context(balance_age_s=24 * 3600)).stale == 0  # at the limit
    assert run(state, customer_context(balance_age_s=24 * 3600 + 1)).stale == 1
    assert run(state, customer_context(balance_age_s=24 * 3600 + 1, contracts=2)).stale == 2
    assert run(state, customer_context(income_age_s=24 * 3600 + 1)).stale == 1
    assert run(state, None).stale == 0


def test_counts_blocking_conflicts() -> None:
    state = make_state(conflicts=[
        {"field": "declared_monthly_income", "sources": ["mcp", "conversation:msg-1"],
         "blocking": True},
        {"field": "other", "sources": ["a", "b"], "blocking": False},
    ])
    assert run(state, None).conflict == 1


def test_emits_event_with_counts_only() -> None:
    store = InMemoryRunStore()
    run(make_state(), customer_context(balance_age_s=99 * 3600), store)
    (event,) = store.all_events()
    assert (event.event, event.step, event.status, event.component) == (
        "context.validator", "validator", "ok", "python",
    )
    assert event.data == {"missing": 2, "conflict": 0, "stale": 1}
