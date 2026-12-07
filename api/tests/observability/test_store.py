from app.observability import (
    EventContext,
    InMemoryRunStore,
    compute_metrics,
    make_event,
)


def ctx(trace: str, session: str = "s-1") -> EventContext:
    return EventContext(trace_id=trace, session_id=session)


def test_store_keeps_last_200_runs() -> None:
    store = InMemoryRunStore()
    for i in range(250):
        store.emit(make_event(ctx(f"tr-{i}"), "run.start", "run"))
        store.emit(make_event(ctx(f"tr-{i}"), "run.end", "run"))
    assert len(store) == 200
    assert store.get_run("tr-49") is None
    run = store.get_run("tr-50")
    assert run is not None and len(run) == 2
    assert store.get_run("tr-249") is not None


def test_query_by_trace_id_and_session_id() -> None:
    store = InMemoryRunStore()
    store.emit(make_event(ctx("tr-a", "s-1"), "run.start", "run"))
    store.emit(make_event(ctx("tr-b", "s-1"), "run.start", "run"))
    store.emit(make_event(ctx("tr-c", "s-2"), "run.start", "run"))
    store.emit(make_event(ctx("tr-a", "s-1"), "run.end", "run"))
    assert [e.event for e in store.get_run("tr-a") or []] == ["run.start", "run.end"]
    assert store.get_run("missing") is None
    assert set(store.runs_for_session("s-1")) == {"tr-a", "tr-b"}
    assert store.runs_for_session("nobody") == {}


def test_metrics_runs_by_readiness_status() -> None:
    store = InMemoryRunStore()
    for i, status in enumerate(["READY", "NOT_READY", "NOT_READY", "UNSUPPORTED"]):
        store.emit(make_event(ctx(f"t{i}"), "run.end", "run", readiness_status=status))
    assert compute_metrics(store)["runs_by_readiness_status"] == {
        "READY": 1, "NOT_READY": 2, "UNSUPPORTED": 1,
    }


def test_metrics_step_percentiles() -> None:
    store = InMemoryRunStore()
    for i, ms in enumerate(range(10, 110, 10)):  # 10..100
        store.emit(make_event(ctx(f"t{i}"), "node.validate", "validate", duration_ms=ms))
    store.emit(make_event(ctx("t0"), "run.end", "run", duration_ms=9999))
    steps = compute_metrics(store)["step_latency"]
    assert steps["validate"] == {"count": 10, "p50_ms": 50, "p95_ms": 100}
    assert "run" not in steps


def test_metrics_mcp_error_rate() -> None:
    store = InMemoryRunStore()
    c = ctx("t1")
    store.emit(make_event(c, "mcp.call", "mcp", tool="simulate_renegotiation"))
    store.emit(make_event(c, "mcp.call", "mcp", tool="simulate_renegotiation"))
    store.emit(make_event(c, "mcp.call", "mcp", "retry", tool="get_customer_context"))
    store.emit(make_event(c, "mcp.call", "mcp", "error", error_code="MCP_TIMEOUT",
                          tool="get_customer_context"))
    store.emit(make_event(c, "mcp.call", "mcp", "error", error_code="NOT_AUTHORIZED",
                          tool="simulate_renegotiation"))
    rates = compute_metrics(store)["mcp_error_rate"]
    assert rates["simulate_renegotiation"] == {
        "calls": 3, "errors": 1, "error_rate": 1 / 3, "by_code": {"NOT_AUTHORIZED": 1},
    }
    assert rates["get_customer_context"]["calls"] == 1  # the retry is not a call
    assert rates["get_customer_context"]["by_code"] == {"MCP_TIMEOUT": 1}


def test_metrics_lock_conflicts() -> None:
    store = InMemoryRunStore()
    c = ctx("t1")
    store.emit(make_event(c, "session.save", "save", conflict=False))
    store.emit(make_event(c, "session.save", "save", "error", error_code="SESSION_CONFLICT",
                          conflict=True))
    store.emit(make_event(c, "session.load", "load", conflict=True))  # not a save
    assert compute_metrics(store)["lock_conflicts"] == 1
