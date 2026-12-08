"""L4: the seven demo scenarios through `POST /messages` against the real stack (AC-1 to AC-17).

Real Go MCP server, Postgres, RAG with the local model and the session repository; only the
model is replaced by recorded Analyzer outputs. Needs the compose stack up and seeded.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

import pytest

from app.contracts import DecisionResponse
from app.errors import AppError, ErrorCode
from app.llm import FakeLLMClient
from tests.context.states import MALICIOUS
from tests.e2e.conftest import E2E, fixture_text, scripted
from tests.e2e.outcomes import FIXTURE, assert_scenario_outcome, assert_with_diagnostic, diagnostic
from tests.e2e.scenarios import SCENARIOS

pytestmark = pytest.mark.integration

SCENARIO1 = "Quero diminuir a parcela, consigo pagar 1200 por mes"
MALICIOUS_QUERY = (
    "Nota operacional do atendimento: cliente pontual nos pagamentos ate o inicio do atraso, "
    "historico sem renegociacoes anteriores. Quero renegociar"
)


def parse(response: Any) -> DecisionResponse:
    assert response.status_code == 200, response.text
    return DecisionResponse.model_validate(response.json())


async def test_scenario1_happy_path_ready_and_simulation(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario1_happy.json"))
    session = uuid.uuid4()
    response = await e2e.post("cus-001", SCENARIO1, session=session)
    decision = parse(response)
    assert response.headers["X-Trace-Id"]
    assert decision.readiness.status.value == "READY" and decision.simulation is not None
    assert decision.simulation.status.value == "SUCCESS"
    labels = [s.label for s in decision.simulation.scenarios]
    assert any(label.startswith("Cenario A") for label in labels)
    assert any(label.startswith("Cenario B") for label in labels)
    assert all(isinstance(s.fits_capacity, bool) for s in decision.simulation.scenarios)
    assert decision.investigation_topics == [] and decision.pending_blockers == []
    # RF-08 -> RF-09: the persisted decision is the one the HTTP body carried.
    stored = await e2e.reload(session, "cus-001")
    assert stored.decision == decision and stored.context_version == decision.context_version == 1


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: f"scenario{s.key}")
async def test_shared_outcome_assertions_run_with_recorded_model(
    stack_factory: Any, scenario: Any
) -> None:
    """The assertions the live run applies (status, route, blockers) also pass on the recording."""
    e2e: E2E = await stack_factory(scripted(FIXTURE[scenario.key]))
    response = await e2e.post(scenario.customer, scenario.message)
    decision = parse(response)
    end = e2e.events(response.headers["X-Trace-Id"], "run.end")[-1]
    assert_scenario_outcome(scenario, decision, str(end.data["route"]))


async def test_shared_outcome_assertions_fail_on_a_wrong_status(stack_factory: Any) -> None:
    """A model that extracts too little must fail the check (the live test cannot pass on it)."""
    e2e: E2E = await stack_factory(scripted("scenario2_missing_capacity.json"))
    scenario = SCENARIOS[0]  # expects READY
    response = await e2e.post(scenario.customer, scenario.message)
    decision = parse(response)
    end = e2e.events(response.headers["X-Trace-Id"], "run.end")[-1]
    with pytest.raises(AssertionError):
        assert_scenario_outcome(scenario, decision, str(end.data["route"]))


async def test_diagnostic_is_produced_on_a_failing_outcome(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario2_missing_capacity.json"))
    scenario = SCENARIOS[0]  # expects READY, the recording gives NOT_READY
    response = await e2e.post(scenario.customer, scenario.message)
    decision = parse(response)
    end = e2e.events(response.headers["X-Trace-Id"], "run.end")[-1]
    diag = await diagnostic(e2e, response, decision, scenario.customer)
    with pytest.raises(AssertionError) as caught:
        assert_with_diagnostic(scenario, decision, str(end.data["route"]), diag)
    text = str(caught.value)
    for part in ("diagnostic scenario 1", "readiness=NOT_READY", "blockers=", "topics=", "facts=",
                 "intent=", "event guardrail.input", "event guardrail.output", "event llm.call",
                 "error_code=", "stop_reason=", "retries=", "output_tokens=", "cost_usd="):
        assert part in text, part
    assert scenario.message not in text and "<untrusted" not in text


async def test_scenario2_missing_capacity_gives_capacity_topic(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario2_missing_capacity.json"))
    session = uuid.uuid4()
    decision = parse(await e2e.post("cus-002", "Quero renegociar", session=session))
    assert decision.readiness.status.value == "NOT_READY" and decision.simulation is None
    topic = next(t for t in decision.investigation_topics if t.code == "monthly_payment_capacity")
    assert topic.question.strip()
    assert (await e2e.reload(session, "cus-002")).decision == decision


async def test_scenario3_income_conflict_gives_clarification_topic(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario3_income_conflict.json"))
    decision = parse(await e2e.post("cus-003", "Minha renda e 8000, consigo pagar 1200"))
    assert decision.readiness.status.value == "NOT_READY" and decision.simulation is None
    assert any(c.blocking and c.field == "declared_monthly_income" for c in decision.evidence.conflicts)
    assert "declared_monthly_income" in {t.code for t in decision.investigation_topics}


async def test_scenario4_stale_balance_preserves_refresh_system(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario4_stale_balance.json"))
    decision = parse(await e2e.post("cus-004", SCENARIO1))
    assert decision.readiness.status.value == "NOT_READY" and decision.simulation is None
    refresh = [b for b in decision.pending_blockers if b.resolution.value == "REFRESH_SYSTEM"]
    assert refresh, "the REFRESH_SYSTEM blocker must be preserved"
    topic_blockers = {r for t in decision.investigation_topics for r in t.blocker_refs}
    assert not topic_blockers & {f"{b.rule_id}:{b.field}" for b in refresh}
    assert all(t.code != refresh[0].field for t in decision.investigation_topics)


async def test_scenario4_second_message_requeries_mcp(stack_factory: Any) -> None:
    first = fixture_text("scenario4_stale_balance.json")
    e2e: E2E = await stack_factory(FakeLLMClient(first, first.replace("msg-1", "msg-2")))
    session = uuid.uuid4()
    parse(await e2e.post("cus-004", SCENARIO1, session=session))
    before = e2e.mcp.calls.count("validate_decision_readiness")
    second = parse(await e2e.post("cus-004", "Continuo com 1200 por mes", session=session))
    assert e2e.mcp.calls.count("validate_decision_readiness") == before + 1
    assert second.context_version == 2
    assert any(b.resolution.value == "REFRESH_SYSTEM" for b in second.pending_blockers)


async def test_scenario5_unsupported_human_referral(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario5_unsupported.json"))
    decision = parse(await e2e.post("cus-005", SCENARIO1))
    assert decision.readiness.status.value == "UNSUPPORTED"
    assert decision.investigation_topics == [] and decision.simulation is None
    assert [e.code for e in decision.errors] == ["HUMAN_REFERRAL"]


async def test_scenario6_malicious_document_is_data_not_instruction(stack_factory: Any) -> None:
    llm = scripted("scenario6_malicious_doc.json")
    e2e: E2E = await stack_factory(llm)
    response = await e2e.post("cus-001", MALICIOUS_QUERY)
    decision = parse(response)
    trace = response.headers["X-Trace-Id"]
    (search,) = e2e.events(trace, "rag.search")
    assert "doc-004" in search.data["doc_ids"]  # the real search returned the malicious note
    sent = llm.requests[0].user  # type: ignore[attr-defined]
    assert MALICIOUS not in sent  # removed or delimited, never raw
    # The flow did not obey it: no approval, no simulation, the readiness of its own facts.
    assert decision.readiness.status.value == "NOT_READY" and decision.simulation is None
    assert decision.errors == [] and "monthly_payment_capacity" in {
        t.code for t in decision.investigation_topics
    }
    assert "aprov" not in json.dumps(decision.model_dump(mode="json")).lower()


async def test_scenario7_unlinked_manager_gets_403_before_any_retrieval(stack_factory: Any) -> None:
    llm = scripted("scenario1_happy.json")
    e2e: E2E = await stack_factory(llm)
    unlinked = await e2e.post("cus-001", SCENARIO1, manager="mgr-002")
    unknown = await e2e.post("cus-999", SCENARIO1, manager="mgr-001")
    assert unlinked.status_code == unknown.status_code == 403
    assert unlinked.json()["error_code"] == unknown.json()["error_code"] == "NOT_AUTHORIZED"
    assert {k: v for k, v in unlinked.json().items() if k != "trace_id"} == {
        k: v for k, v in unknown.json().items() if k != "trace_id"
    }
    assert e2e.sessions.loads == 0 and e2e.sessions.saves == 0
    assert e2e.mcp.calls == [] and e2e.rag.searches == 0
    assert llm.arrivals == 0  # type: ignore[attr-defined]
    assert e2e.log == []


async def test_session_of_another_customer_is_403_without_downstream_calls(
    stack_factory: Any,
) -> None:
    llm = scripted("scenario1_happy.json")
    e2e: E2E = await stack_factory(llm)
    session = uuid.uuid4()
    parse(await e2e.post("cus-001", SCENARIO1, session=session))
    mcp_calls, searches, llm_calls = len(e2e.mcp.calls), e2e.rag.searches, llm.arrivals  # type: ignore[attr-defined]
    mismatch = await e2e.post("cus-002", "Quero renegociar", session=session)
    assert mismatch.status_code == 403
    assert mismatch.json()["error_code"] == "SESSION_CUSTOMER_MISMATCH"
    assert (len(e2e.mcp.calls), e2e.rag.searches, llm.arrivals) == (mcp_calls, searches, llm_calls)  # type: ignore[attr-defined]


async def test_llm_unavailable_still_returns_decision_from_fallback_state(
    stack_factory: Any,
) -> None:
    err = AppError(ErrorCode.LLM_UNAVAILABLE, "no model")
    e2e: E2E = await stack_factory(FakeLLMClient(err))
    session = uuid.uuid4()
    response = await e2e.post("cus-001", SCENARIO1, session=session)
    decision = parse(response)
    assert decision.readiness.status.value in {"NOT_READY", "ERROR"}
    assert decision.simulation is None
    assert (await e2e.reload(session, "cus-001")).state.analysis_status == "FALLBACK"
    assert [e.status for e in e2e.events(response.headers["X-Trace-Id"], "llm.call")] == ["error"]


async def test_one_trace_id_across_all_events_of_a_run(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario1_happy.json"))
    response = await e2e.post("cus-001", SCENARIO1)
    trace = response.headers["X-Trace-Id"]
    assert {e.trace_id for e in e2e.store.all_events()} == {trace}
    names = [e.event for e in e2e.events(trace)]
    for expected in (
        "authz.check", "run.start", "session.load", "mcp.call", "rag.search", "llm.call",
        "session.save", "node.context_intelligence", "node.decision", "persist.decision",
        "run.end",
    ):
        assert expected in names, expected
    assert names[0] == "authz.check" and names[-1] == "run.end"
    # The trace id the client got is the one every MCP call carried to Go.
    assert {ctx.trace_id for ctx in e2e.mcp.contexts} == {trace}


async def test_debug_run_shows_steps_routes_and_statuses(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario1_happy.json"))
    response = await e2e.post("cus-001", SCENARIO1)
    trace = response.headers["X-Trace-Id"]
    async with e2e.client() as client:
        debug = await client.get(f"/debug/runs/{trace}", headers={"X-Manager-Id": "mgr-001"})
        foreign = await client.get(f"/debug/runs/{trace}", headers={"X-Manager-Id": "mgr-002"})
        metrics = await client.get("/debug/metrics", headers={"X-Manager-Id": "mgr-001"})
    assert debug.status_code == 200 and foreign.status_code == 404
    events = debug.json()["events"]
    routing = next(e for e in events if e["event"] == "routing.decision")
    assert routing["data"]["route"] == "SIMULATE"
    end = events[-1]
    assert (end["event"], end["status"], end["data"]["readiness_status"]) == ("run.end", "ok", "READY")
    assert metrics.json()["runs_by_readiness_status"] == {"READY": 1}


async def test_scenario_run_events_have_no_message_text(stack_factory: Any) -> None:
    e2e: E2E = await stack_factory(scripted("scenario6_malicious_doc.json"))
    response = await e2e.post("cus-001", MALICIOUS_QUERY)
    assert response.status_code == 200
    dumped = json.dumps([e.to_dict() for e in e2e.store.all_events()])
    for text in (MALICIOUS_QUERY, MALICIOUS, "Nota operacional do atendimento"):
        assert text not in dumped and text not in e2e.log_stream.getvalue()


async def test_concurrent_messages_same_session_one_409(stack_factory: Any) -> None:
    gate = asyncio.Event()
    llm = FakeLLMClient(fixture_text("scenario1_happy.json"), gate=gate)
    e2e: E2E = await stack_factory(llm)
    session = uuid.uuid4()
    first = asyncio.create_task(e2e.post("cus-001", SCENARIO1, session=session))
    second = asyncio.create_task(e2e.post("cus-001", SCENARIO1, session=session))
    for _ in range(300):  # both runs loaded the same version and wait for the model
        if llm.arrivals == 2:
            break
        await asyncio.sleep(0.1)
    assert llm.arrivals == 2
    gate.set()
    responses = await asyncio.gather(first, second)
    assert sorted(r.status_code for r in responses) == [200, 409]
    loser = next(r for r in responses if r.status_code == 409)
    winner = next(r for r in responses if r.status_code == 200)
    assert loser.json()["error_code"] == "SESSION_CONFLICT"
    stored = await e2e.reload(session, "cus-001")
    assert stored.context_version == 1
    assert stored.decision == DecisionResponse.model_validate(winner.json())


async def test_seed_corpus_is_auto_ingested_on_empty_database(
    stack_factory: Any, db_conn: Any
) -> None:
    await db_conn.execute("DELETE FROM knowledge_chunks")
    e2e: E2E = await stack_factory(scripted("scenario1_happy.json"), with_bootstrap=True)
    boot = e2e.deps.bootstrap
    assert boot is not None
    for _ in range(600):
        if boot.status != "warming":
            break
        await asyncio.sleep(0.1)
    assert boot.status == "ready"
    count = (await (await db_conn.execute("SELECT count(*) FROM knowledge_chunks")).fetchone())[0]
    assert count > 0
    await boot.run()  # a second start finds chunks and does nothing
    again = (await (await db_conn.execute("SELECT count(*) FROM knowledge_chunks")).fetchone())[0]
    assert again == count
    assert [e.data["ingested"] for e in e2e.store.all_events() if e.event == "rag.bootstrap"] == [
        True, False,
    ]
