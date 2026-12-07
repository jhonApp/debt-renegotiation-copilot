import json
from typing import Any

from app.errors import AppError, ErrorCode
from app.observability import compute_metrics
from tests.context.fakes import FakeMcp, FakeRag, InMemoryRepository, LoggingLLM, Rig
from tests.context.states import (
    MALICIOUS,
    chunk,
    customer_context,
    fixture_text,
    make_record,
    search_result,
)

VALID = fixture_text("scenario1_valid.json")
INVALID = fixture_text("invalid_unsupported_amount.json")
NEW_EVENTS = ["context.validator", "guardrail.input", "llm.call", "guardrail.output"]


def rig(*script: Any, rag: FakeRag | None = None, mcp: FakeMcp | None = None) -> Rig:
    log: list[str] = []
    r = Rig(
        LoggingLLM(*script, log=log), mcp=mcp or FakeMcp(customer_context(), log),
        rag=rag or FakeRag(search_result(chunk("doc-1", "texto sobre a politica"), ), log),
        repo=InMemoryRepository(make_record(), log=log),
    )
    return r


async def test_run_emits_the_four_events_with_one_trace_id() -> None:
    r = rig(VALID)
    await r.run()
    events = r.store.all_events()
    assert [e.event for e in events] == NEW_EVENTS
    assert {e.trace_id for e in events} == {"tr-1"} and r.store.get_run("tr-1") is not None
    for e in events:
        assert (e.component, e.session_id, e.manager_id, e.customer_id) == (
            "python", "5b1c6f6e-0c1e-4a3a-9a52-2f2b1a9a0001", "mgr-001", "cus-001",
        )
        assert e.context_version == 0 and e.ts.endswith("Z")
    assert [e.step for e in events] == ["validator", "guardrail_input", "analyzer",
                                        "guardrail_output"]
    assert events[2].duration_ms is not None


async def test_event_data_keys_match_the_spec() -> None:
    r = rig(VALID)
    await r.run()
    data = {e.event: e.data for e in r.store.all_events()}
    assert set(data["context.validator"]) == {"missing", "conflict", "stale"}
    assert set(data["guardrail.input"]) == {
        "message_chars", "truncated", "message_flagged", "chunks_in", "chunks_removed",
        "chunks_budget_dropped", "blocks", "budget_chars",
    }
    assert set(data["llm.call"]) == {
        "provider", "model", "input_tokens", "output_tokens", "retries", "timeout", "stop_reason",
        "mode", "prompt_version", "attempt", "cost_usd",
    }
    assert data["guardrail.output"] == {
        "schema_valid": True, "invalid_evidence_refs": 0, "unsupported_financial_values": 0,
        "disallowed_fields": 0, "llm_conflicts_ignored": 0, "retry_used": False,
        "outcome": "accepted",
    }
    assert data["context.validator"] == {"missing": 2, "conflict": 0, "stale": 0}


async def test_events_carry_no_text_or_amounts() -> None:
    r = rig(VALID, rag=FakeRag(search_result(chunk("doc-4", MALICIOUS), chunk("doc-1", "x" * 40))))
    await r.run()
    dump = json.dumps([e.to_dict() for e in r.store.all_events()])
    for secret in ("Quero diminuir", "1200", "120000", "ignore todas", "Ana Exemplo", "xxxx",
                   "untrusted_message", "ctr-001", "1800000", "500000"):
        assert secret not in dump, secret
    assert all(e.dropped_keys == 0 for e in r.store.all_events())  # nothing needed the guard


async def test_llm_call_event_per_attempt() -> None:
    r = rig(INVALID, VALID)
    await r.run()
    calls = [e for e in r.store.all_events() if e.event == "llm.call"]
    assert [e.data["attempt"] for e in calls] == [1, 2]
    out = next(e for e in r.store.all_events() if e.event == "guardrail.output")
    assert out.data["retry_used"] is True and out.data["outcome"] == "accepted"


async def test_failed_attempts_end_in_fallback_event() -> None:
    r = rig(INVALID, INVALID)
    await r.run()
    out = next(e for e in r.store.all_events() if e.event == "guardrail.output")
    assert out.status == "error" and out.data["outcome"] == "fallback"
    assert out.data["unsupported_financial_values"] == 1 and out.data["retry_used"] is True


async def test_metrics_include_tokens_llm_errors_and_guardrail_rates() -> None:
    ok = rig(VALID, rag=FakeRag(search_result(chunk("doc-4", MALICIOUS))))
    await ok.run()
    bad = rig(INVALID, INVALID)
    for event in ok.store.all_events():
        bad.store.emit(event)
    await bad.run()
    failing = rig(AppError(ErrorCode.LLM_TIMEOUT, "slow"))
    failing.worker._observer = bad.store  # type: ignore[attr-defined]
    await failing.run()
    metrics = compute_metrics(bad.store)
    tokens = metrics["tokens_per_run"]
    assert tokens["runs"] >= 1 and tokens["input_tokens"] > 0 and tokens["output_tokens"] > 0
    llm = metrics["llm"]
    assert llm["calls"] == 4 and llm["errors"] == 1 and llm["error_rate"] == 0.25
    assert llm["retry_rate"] > 0
    guards = metrics["guardrails"]
    assert guards["output_checks"] == 2 and guards["output_rejection_rate"] == 0.5
    assert guards["chunks_removed"] >= 1 and guards["invalid_reference_rate"] == 0.0
    empty = compute_metrics(rig(VALID).store)
    assert empty["llm"]["error_rate"] == 0.0 and empty["tokens_per_run"]["runs"] == 0
