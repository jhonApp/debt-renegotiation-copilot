"""Simulated authentication, trace ids and the link check (AC-7 unit, AC-8)."""

from __future__ import annotations

import pytest

from tests.http.fakes import (
    FakeContextRunner,
    SpyLinkChecker,
    body,
    client_for,
    headers,
    make_deps,
)


@pytest.mark.parametrize("manager", [None, "", "   ", "mgr 001", "mgr/001", "x" * 65, "mgr;drop"])
async def test_missing_blank_or_invalid_manager_header_is_401(manager: str | None) -> None:
    rig = make_deps()
    hdrs = {"X-Manager-Id": manager} if manager is not None else {}
    async with client_for(rig.app) as client:
        response = await client.post("/messages", json=body(), headers=hdrs)
    assert response.status_code == 401
    assert response.json()["error_code"] == "UNAUTHENTICATED"
    assert rig.log == []  # no link check, no graph


async def test_401_before_body_validation() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post("/messages", content=b"{not json", headers={})
    assert response.status_code == 401
    assert rig.links.calls == []


async def test_unlinked_manager_never_reaches_graph() -> None:
    rig = make_deps(links=SpyLinkChecker(set()))
    async with client_for(rig.app) as client:
        response = await client.post("/messages", json=body(), headers=headers("mgr-002"))
    assert response.status_code == 403
    assert response.json()["error_code"] == "NOT_AUTHORIZED"
    assert rig.context.calls == [] and rig.decision.calls == []
    run = rig.deps.store.get_run(response.headers["X-Trace-Id"]) or []
    assert [(e.event, e.status, e.error_code) for e in run] == [
        ("authz.check", "error", "NOT_AUTHORIZED")
    ]
    assert run[0].data == {"linked": False}


async def test_unknown_customer_same_403_as_unlinked() -> None:
    rig = make_deps(links=SpyLinkChecker({("mgr-001", "cus-001")}))
    async with client_for(rig.app) as client:
        unlinked = await client.post(
            "/messages", json=body(customer_id="cus-002"), headers=headers("mgr-001")
        )
        unknown = await client.post(
            "/messages", json=body(customer_id="cus-999"), headers=headers("mgr-001")
        )
    assert unlinked.status_code == unknown.status_code == 403
    strip = lambda r: {k: v for k, v in r.json().items() if k != "trace_id"}  # noqa: E731
    assert strip(unlinked) == strip(unknown)
    assert rig.context.calls == []


async def test_link_check_runs_before_session_load() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post("/messages", json=body(), headers=headers())
    assert response.status_code == 200
    assert rig.log == ["link", "context", "decision"]


async def test_linked_manager_event_is_ok_and_carries_no_text() -> None:
    rig = make_deps(context=FakeContextRunner())
    async with client_for(rig.app) as client:
        response = await client.post("/messages", json=body(), headers=headers())
    run = rig.deps.store.get_run(response.headers["X-Trace-Id"]) or []
    authz = next(e for e in run if e.event == "authz.check")
    assert (authz.status, authz.data) == ("ok", {"linked": True})
