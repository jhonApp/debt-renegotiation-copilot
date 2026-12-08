"""Debug routes: contract, per-manager filter, switch and metrics (AC-13)."""

from __future__ import annotations

from app.contracts import DecisionResponse  # noqa: F401  (kept for readability of the contract)
from tests.http.fakes import SESSION, SpyLinkChecker, body, client_for, headers, make_deps

TWO = {("mgr-001", "cus-001"), ("mgr-002", "cus-001")}


async def run_one(client, manager="mgr-001", trace=None):  # type: ignore[no-untyped-def]
    extra = {"X-Trace-Id": trace} if trace else {}
    response = await client.post("/messages", json=body(), headers=headers(manager, **extra))
    assert response.status_code == 200
    return response.headers["X-Trace-Id"]


async def test_run_by_trace_id_returns_events_in_order() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        trace = await run_one(client)
        response = await client.get(f"/debug/runs/{trace}", headers=headers())
    assert response.status_code == 200
    data = response.json()
    assert data["trace_id"] == trace
    assert [e["event"] for e in data["events"]] == [
        "authz.check", "run.start", "node.context_intelligence", "node.decision", "run.end",
    ]
    assert data["events"][-1]["data"]["readiness_status"] == "READY"
    assert response.headers["X-Trace-Id"] != trace  # the id of the debug request itself


async def test_runs_by_session_lists_only_managers_runs() -> None:
    rig = make_deps(links=SpyLinkChecker(TWO))
    async with client_for(rig.app) as client:
        mine = await run_one(client, "mgr-001")
        await run_one(client, "mgr-002")
        response = await client.get(f"/debug/runs?session_id={SESSION}", headers=headers())
    data = response.json()
    assert response.status_code == 200 and data["session_id"] == str(SESSION)
    assert [r["trace_id"] for r in data["runs"]] == [mine]
    run = data["runs"][0]
    assert run["event_count"] == 5 and run["status"] == "ok" and run["readiness_status"] == "READY"


async def test_metrics_contract() -> None:
    rig = make_deps(links=SpyLinkChecker(TWO))
    async with client_for(rig.app) as client:
        await run_one(client, "mgr-001")
        await run_one(client, "mgr-002")
        response = await client.get("/debug/metrics", headers=headers("mgr-003"))
    data = response.json()
    assert response.status_code == 200
    assert data["runs"] == 2 and data["runs_by_readiness_status"] == {"READY": 2}
    for key in ("step_latency", "mcp_error_rate", "lock_conflicts", "rag_empty_rate",
                "dropped_keys"):
        assert key in data


async def test_foreign_manager_gets_404() -> None:
    rig = make_deps(links=SpyLinkChecker(TWO))
    async with client_for(rig.app) as client:
        trace = await run_one(client, "mgr-001")
        foreign = await client.get(f"/debug/runs/{trace}", headers=headers("mgr-002"))
        unknown = await client.get("/debug/runs/nonexistent", headers=headers("mgr-002"))
    assert foreign.status_code == unknown.status_code == 404
    assert foreign.json()["error_code"] == "NOT_FOUND"
    assert foreign.json()["message"] == unknown.json()["message"]


async def test_debug_requires_manager_header() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        for path in ("/debug/runs/abc", f"/debug/runs?session_id={SESSION}", "/debug/metrics"):
            response = await client.get(path)
            assert response.status_code == 401, path
            assert response.json()["error_code"] == "UNAUTHENTICATED"


async def test_disabled_routes_answer_404() -> None:
    rig = make_deps(env={"DEBUG_ROUTES_ENABLED": "false"})
    async with client_for(rig.app) as client:
        for path in ("/debug/runs/abc", f"/debug/runs?session_id={SESSION}", "/debug/metrics"):
            response = await client.get(path, headers=headers())
            assert response.status_code == 404, path
            assert response.json()["error_code"] == "NOT_FOUND"
        no_header = await client.get("/debug/metrics")
        assert no_header.status_code == 404  # the switch wins over authentication


async def test_bad_session_id_is_400() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        for query in ("", "?session_id=nope", "?session_id="):
            response = await client.get(f"/debug/runs{query}", headers=headers())
            assert response.status_code == 400
            assert response.json()["error_code"] == "INVALID_ARGS"
