import asyncio
import json
from typing import Any

import pytest

from app.contracts import CustomerContextResponse
from app.errors import AppError, ErrorCode, SessionConflictError, SessionCustomerMismatch
from app.llm import FakeLLMClient
from app.mcp_client import McpClient, RawToolResult, Role
from tests.context.fakes import (
    MESSAGE,
    FakeMcp,
    FakeRag,
    InMemoryRepository,
    LoggingLLM,
    Rig,
    call_ctx,
    message_request,
)
from tests.context.states import (
    MALICIOUS,
    NOW,
    chunk,
    conversation_fact,
    customer_context,
    fixture_text,
    make_record,
    make_state,
    search_result,
)

VALID = fixture_text("scenario1_valid.json")


def valid_for(ref: str) -> str:
    return VALID.replace("msg-1", ref)


def llm(rig_log: list[str], *script: Any) -> LoggingLLM:
    return LoggingLLM(*script, log=rig_log)


def make_rig(*script: Any, **kwargs: Any) -> Rig:
    log: list[str] = kwargs.pop("log", [])
    rig = Rig(llm(log, *script), mcp=kwargs.pop("mcp", None) or FakeMcp(customer_context(), log),
              rag=kwargs.pop("rag", None) or FakeRag(search_result(), log),
              repo=kwargs.pop("repo", None) or InMemoryRepository(make_record(), log=log),
              **kwargs)
    rig.log = log
    return rig


def facts(record: Any, name: str) -> list[Any]:
    return [f for f in record.state.facts if f.field == name]


async def test_steps_run_in_order() -> None:
    rig = make_rig(VALID)
    saved = await rig.run()
    assert rig.log == ["load", "mcp", "rag", "llm", "save"]
    assert rig.store.all_events()[0].event == "context.validator"
    assert [e.event for e in rig.store.all_events()] == [
        "context.validator", "guardrail.input", "llm.call", "guardrail.output",
    ]
    assert saved.context_version == 1 and saved.state.analysis_status == "OK"
    assert facts(saved, "monthly_payment_capacity")[0].value == 120000


async def test_only_context_tool_is_called() -> None:
    rig = make_rig(VALID)
    await rig.run()
    (ctx, req), = rig.mcp.calls
    assert ctx.role is Role.CONTEXT and req.customer_id == "cus-001"
    assert ctx.manager_id == "mgr-001"

    tools: list[str] = []

    class Transport:
        async def call(self, tool: str, arguments: dict[str, Any], timeout_s: float) -> RawToolResult:
            tools.append(tool)
            return RawToolResult(False, customer_context().model_dump_json())

    real = Rig(llm([], VALID), mcp=McpClient(Transport()))  # type: ignore[arg-type]
    await real.run()
    assert tools == ["get_customer_context"]
    wrong = Rig(llm([], VALID))
    with pytest.raises(AppError) as info:
        await wrong.worker.run(call_ctx(role=Role.DECISION), message_request())
    assert info.value.code is ErrorCode.TOOL_NOT_ALLOWED and wrong.mcp.calls == []


async def test_rag_query_is_the_message_cut_to_2000() -> None:
    rig = make_rig(VALID)
    await rig.run("p" * 3500)
    assert rig.rag.queries == [("cus-001", "p" * 2000)]


async def test_one_retry_with_error_codes_then_accepted() -> None:
    rig = make_rig(fixture_text("invalid_unsupported_amount.json"), VALID)
    saved = await rig.run()
    assert len(rig.llm.requests) == 2
    first, second = rig.llm.requests
    assert "rejected" not in first.user and "VALUE_NOT_IN_TEXT" in second.user
    assert "999900" not in second.user and second.user.startswith(first.user)
    assert saved.state.analysis_status == "OK"
    assert facts(saved, "monthly_payment_capacity")[0].value == 120000


async def test_truncated_response_is_retried_with_a_larger_limit() -> None:
    from app.context.analyzer import MAX_OUTPUT_TOKENS, RETRY_MAX_OUTPUT_TOKENS
    from app.llm import LLMResponse

    cut = LLMResponse(
        text=VALID[:40], input_tokens=900, output_tokens=MAX_OUTPUT_TOKENS, stop_reason="length",
        model="m",
    )
    rig = make_rig(cut, VALID)
    saved = await rig.run()
    first, second = rig.llm.requests
    assert first.max_output_tokens == MAX_OUTPUT_TOKENS == 1600
    assert second.max_output_tokens == RETRY_MAX_OUTPUT_TOKENS > first.max_output_tokens
    assert "SCHEMA_INVALID" in second.user
    assert saved.state.analysis_status == "OK"
    calls = [e for e in rig.store.all_events() if e.event == "llm.call"]
    assert [(e.status, e.data["stop_reason"], e.data["attempt"]) for e in calls] == [
        ("ok", "length", 1), ("ok", "end", 2),
    ]


async def test_retry_failure_reports_its_error_code_and_falls_back() -> None:
    from app.llm import LLMResponse

    cut = LLMResponse(text=VALID[:40], input_tokens=900, output_tokens=800, stop_reason="length",
                      model="m")
    rig = make_rig(cut, AppError(ErrorCode.LLM_BAD_RESPONSE, "bad"))
    saved = await rig.run()
    assert saved.state.analysis_status == "FALLBACK"
    calls = [e for e in rig.store.all_events() if e.event == "llm.call"]
    assert [(e.status, e.error_code, e.data["attempt"]) for e in calls] == [
        ("ok", None, 1), ("error", "LLM_BAD_RESPONSE", 2),
    ]


async def test_second_violation_falls_back_without_new_facts() -> None:
    bad = fixture_text("invalid_unsupported_amount.json")
    loaded = make_state(facts=[conversation_fact("monthly_payment_capacity", 80000)],
                        context_version=1)
    rig = make_rig(bad, bad, repo=InMemoryRepository(make_record(loaded, version=1)))
    saved = await rig.run()
    assert len(rig.llm.requests) == 2  # never a third attempt
    assert saved.state.analysis_status == "FALLBACK"
    assert facts(saved, "monthly_payment_capacity")[0].value == 80000  # last valid state kept
    assert facts(saved, "conditions_version")  # MCP facts still refreshed
    assert saved.context_version == 2


async def test_malicious_chunk_never_reaches_the_llm_request() -> None:
    rag = FakeRag(search_result(chunk("doc-4", MALICIOUS, 0.9), chunk("doc-1", "pagou em dia", 0.4)))
    rig = make_rig(fixture_text("scenario2_objective_only.json"), rag=rag)
    saved = await rig.run("Quero renegociar")
    (request,) = rig.llm.requests
    assert "doc-4" not in request.user and "ignore todas" not in request.user.lower()
    assert "regras anteriores" not in request.user and "pagou em dia" in request.user
    assert saved.state.sources.rag_doc_ids == ["doc-1"]
    guard_event = next(e for e in rig.store.all_events() if e.event == "guardrail.input")
    assert guard_event.data["chunks_removed"] == 1
    assert [g.field for g in saved.state.gaps] == ["monthly_payment_capacity"]
    assert saved.state.intent is not None  # from the message only


async def test_saves_once_with_expected_version() -> None:
    rig = make_rig(
        valid_for("msg-5"), repo=InMemoryRepository(make_record(make_state(context_version=4), 4))
    )
    saved = await rig.run()
    assert len(rig.repo.saves) == 1
    loaded, new_state = rig.repo.saves[0]
    assert loaded.context_version == 4 and new_state.context_version == 5
    assert saved.context_version == 5 and saved.state.context_version == 5
    assert facts(saved, "monthly_payment_capacity")[0].ref == "msg-5"
    assert [e.context_version for e in rig.store.all_events()] == [4, 4, 4, 4]


async def test_session_conflict_propagates_without_retry() -> None:
    rig = make_rig(VALID, repo=InMemoryRepository(make_record(), conflict=True))
    with pytest.raises(SessionConflictError):
        await rig.run()
    assert len(rig.repo.saves) == 1 and len(rig.llm.requests) == 1  # no second run, no retry


async def test_customer_mismatch_escapes_before_any_call() -> None:
    rig = make_rig(VALID, repo=InMemoryRepository(make_record(customer_id="cus-002")))
    with pytest.raises(SessionCustomerMismatch):
        await rig.run(customer="cus-001")
    assert rig.mcp.calls == [] and rig.rag.queries == [] and rig.llm.requests == []
    assert rig.repo.saves == []


async def test_mcp_down_keeps_mcp_facts_and_continues() -> None:
    loaded = make_state(
        facts=[{"field": "conditions_version", "value": "v0", "source": "mcp", "confirmed": True,
                "as_of": NOW.isoformat()}],
        conflicts=[{"field": "declared_monthly_income", "sources": ["mcp", "conversation:msg-1"],
                    "blocking": True}],
        sources={"mcp_as_of": NOW.isoformat(), "rag_doc_ids": []}, context_version=1,
    )
    rig = make_rig(
        valid_for("msg-2"), mcp=FakeMcp(AppError(ErrorCode.MCP_UNAVAILABLE, "down"), []),
        repo=InMemoryRepository(make_record(loaded, version=1)),
    )
    saved = await rig.run()
    assert saved.state.analysis_status == "FALLBACK"
    assert facts(saved, "conditions_version")[0].value == "v0"  # kept
    assert len(saved.state.conflicts) == 1 and saved.state.sources.mcp_as_of == NOW
    assert facts(saved, "monthly_payment_capacity")  # the run continued with the Analyzer
    assert rig.rag.queries and len(rig.llm.requests) == 1
    # contract ids are unknown, so a model-proposed contract_id is rejected
    contract = json.dumps({"facts": [{"field": "contract_id", "value": "ctr-001",
                                      "evidence_refs": ["msg-1"]}]})
    again = make_rig(contract, contract, mcp=FakeMcp(AppError(ErrorCode.MCP_TIMEOUT, "slow"), []))
    result = await again.run()
    assert facts(result, "contract_id") == [] and result.state.analysis_status == "FALLBACK"
    assert "CONTRACT_NOT_IN_MCP" in again.llm.requests[1].user


@pytest.mark.parametrize("code", [ErrorCode.NOT_AUTHORIZED, ErrorCode.NOT_FOUND])
async def test_not_authorized_sends_nothing_to_rag_or_llm(code: ErrorCode) -> None:
    loaded = make_state(facts=[conversation_fact("monthly_payment_capacity", 80000)],
                        context_version=1)
    rig = make_rig(VALID, mcp=FakeMcp(AppError(code, "no"), []),
                   repo=InMemoryRepository(make_record(loaded, version=1)))
    saved = await rig.run()
    assert rig.rag.queries == [] and rig.llm.requests == []
    assert saved.state.analysis_status == "FALLBACK" and saved.context_version == 2
    assert saved.state.facts == loaded.facts and saved.state.sources == loaded.sources


async def test_llm_failure_keeps_state_and_refreshes_mcp_facts() -> None:
    loaded = make_state(facts=[conversation_fact("monthly_payment_capacity", 80000)],
                        context_version=1)
    err = AppError(ErrorCode.LLM_UNAVAILABLE, "down")
    rig = make_rig(err, repo=InMemoryRepository(make_record(loaded, version=1)))
    saved = await rig.run()
    assert saved.state.analysis_status == "FALLBACK"
    assert facts(saved, "monthly_payment_capacity")[0].value == 80000
    assert facts(saved, "conditions_version")[0].source == "mcp"
    assert len(rig.llm.requests) == 1  # a failed call is not retried by the worker
    events = [e for e in rig.store.all_events() if e.event == "llm.call"]
    assert [(e.status, e.error_code) for e in events] == [("error", "LLM_UNAVAILABLE")]
    assert not [e for e in rig.store.all_events() if e.event == "guardrail.output"]


async def test_rag_empty_is_not_an_error() -> None:
    rig = make_rig(fixture_text("scenario2_objective_only.json"), rag=FakeRag(search_result()))
    saved = await rig.run("Quero renegociar")
    assert saved.state.analysis_status == "OK" and saved.state.sources.rag_doc_ids == []
    assert "untrusted_document" not in rig.llm.requests[0].user


async def test_rag_failure_degrades_to_no_documents() -> None:
    rig = make_rig(VALID, rag=FakeRag(AppError(ErrorCode.INTERNAL, "boom")))
    saved = await rig.run()
    assert saved.state.analysis_status == "OK" and saved.state.sources.rag_doc_ids == []
    assert len(rig.llm.requests) == 1


async def test_concurrent_runs_one_wins_one_conflicts_in_memory() -> None:
    """Both runs load version 0 behind the model gate; the second save is refused."""
    gate = asyncio.Event()
    shared = InMemoryRepository(make_record())
    original_save = shared.save

    async def versioned_save(record, new_state, *, trace_id="-"):  # type: ignore[no-untyped-def]
        if shared.record is not None and shared.record.context_version != record.context_version:
            raise SessionConflictError
        return await original_save(record, new_state, trace_id=trace_id)

    shared.save = versioned_save  # type: ignore[method-assign]
    rigs = [Rig(FakeLLMClient(VALID, gate=gate), repo=shared) for _ in range(2)]
    tasks = [asyncio.create_task(r.run()) for r in rigs]
    while sum(r.llm.arrivals for r in rigs) < 2:  # type: ignore[attr-defined]
        await asyncio.sleep(0.005)
    gate.set()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    assert sum(isinstance(r, SessionConflictError) for r in results) == 1
    assert shared.record is not None and shared.record.context_version == 1


def test_message_constant_is_the_demo_message() -> None:
    assert "1200" in MESSAGE
    assert isinstance(customer_context(), CustomerContextResponse)
