"""Run events: `run.start`, `node.*`, `run.end` with one trace id (AC-10)."""

from __future__ import annotations

import pytest

from app.contracts import MessageRequest
from app.errors import AppError, ErrorCode
from app.observability import InMemoryRunStore, compute_metrics
from app.workflow import WorkflowRunner, build_graph
from tests.http.fakes import SESSION, FakeContextRunner, FakeDecisionRunner

REQUEST = MessageRequest(session_id=SESSION, customer_id="cus-001", message="texto secreto do gerente")


def runner(
    store: InMemoryRunStore, context: FakeContextRunner, decision: FakeDecisionRunner
) -> WorkflowRunner:
    return WorkflowRunner(build_graph(context, decision, store), store)


async def test_run_emits_start_nodes_and_end() -> None:
    store = InMemoryRunStore()
    await runner(store, FakeContextRunner(), FakeDecisionRunner()).run("mgr-001", "t-1", REQUEST)
    events = store.get_run("t-1") or []
    assert [(e.event, e.step, e.status) for e in events] == [
        ("run.start", "run", "ok"),
        ("node.context_intelligence", "context_intelligence", "ok"),
        ("node.decision", "decision", "ok"),
        ("run.end", "run", "ok"),
    ]
    start = events[0]
    assert (start.manager_id, start.customer_id, start.session_id) == (
        "mgr-001", "cus-001", str(SESSION)
    )
    assert all(e.duration_ms is not None for e in events[1:])


async def test_run_end_keys_match_the_spec() -> None:
    store = InMemoryRunStore()
    await runner(store, FakeContextRunner(), FakeDecisionRunner("READY")).run(
        "mgr-001", "t-1", REQUEST
    )
    end = (store.get_run("t-1") or [])[-1]
    assert end.data == {
        "readiness_status": "READY", "route": "SIMULATE", "simulation_status": "SUCCESS",
        "error_count": 0,
    }
    assert compute_metrics(store)["runs_by_readiness_status"] == {"READY": 1}

    other = InMemoryRunStore()
    await runner(other, FakeContextRunner(), FakeDecisionRunner("NOT_READY")).run(
        "mgr-001", "t-2", REQUEST
    )
    data = (other.get_run("t-2") or [])[-1].data
    assert (data["route"], data["simulation_status"]) == ("INVESTIGATE", None)


async def test_run_end_on_error_has_code_and_no_readiness_data() -> None:
    store = InMemoryRunStore()
    failing = FakeDecisionRunner(error=AppError(ErrorCode.SESSION_CONFLICT, "x"))
    with pytest.raises(AppError):
        await runner(store, FakeContextRunner(), failing).run("mgr-001", "t-3", REQUEST)
    events = store.get_run("t-3") or []
    end = events[-1]
    assert (end.event, end.status, end.error_code, end.data) == (
        "run.end", "error", "SESSION_CONFLICT", {}
    )
    assert [e.status for e in events if e.event.startswith("node.")] == ["ok", "error"]


async def test_all_events_share_one_trace_id() -> None:
    store = InMemoryRunStore()
    await runner(store, FakeContextRunner(), FakeDecisionRunner()).run("mgr-001", "t-9", REQUEST)
    assert {e.trace_id for e in store.all_events()} == {"t-9"}
    assert len(store) == 1
    assert "texto secreto" not in str([e.to_dict() for e in store.all_events()])


async def test_events_identical_with_trace_turns_on_and_off() -> None:
    """RF-16 AC-1: the bag changes no event of a turn (only the data it carries stays the same)."""

    def shape(events: list) -> list[tuple]:  # type: ignore[type-arg]
        return [(e.event, e.step, e.status, e.error_code, e.data, e.dropped_keys) for e in events]

    runs = []
    for trace in (False, True):
        store = InMemoryRunStore()
        graph = build_graph(FakeContextRunner(), FakeDecisionRunner("READY"), store)
        await WorkflowRunner(graph, store, trace_turns=trace, trace_payloads=trace).run(
            "mgr-001", "t-1", REQUEST
        )
        runs.append(shape(store.get_run("t-1") or []))
    assert runs[0] == runs[1] and len(runs[0]) == 4
