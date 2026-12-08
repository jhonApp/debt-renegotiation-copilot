"""`POST /messages` behavior: shape, headers and validation (AC-1 route shape, AC-9)."""

from __future__ import annotations

import json

import pytest

from app.contracts import DecisionResponse
from tests.http.fakes import SESSION, body, client_for, headers, make_deps


async def test_success_returns_decision_response_and_trace_header() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post("/messages", json=body(), headers=headers())
    assert response.status_code == 200
    trace_id = response.headers["X-Trace-Id"]
    assert len(trace_id) == 32
    decision = DecisionResponse.model_validate(response.json())
    assert decision.session_id == SESSION and decision.readiness.status.value == "READY"
    # The same trace id is on the CallContexts the workers received.
    assert rig.context.calls[0][0].trace_id == trace_id == rig.decision.calls[0][0].trace_id
    assert rig.context.calls[0][0].manager_id == "mgr-001"


async def test_valid_trace_header_is_used() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post(
            "/messages", json=body(), headers=headers(**{"X-Trace-Id": "my-trace_01"})
        )
    assert response.headers["X-Trace-Id"] == "my-trace_01"
    assert rig.deps.store.get_run("my-trace_01") is not None


@pytest.mark.parametrize("trace", ["bad trace!", "x" * 65, "a/b"])
async def test_invalid_trace_id_header_is_replaced(trace: str) -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post(
            "/messages", json=body(), headers=headers(**{"X-Trace-Id": trace})
        )
    assert response.status_code == 200
    assert response.headers["X-Trace-Id"] != trace
    assert len(response.headers["X-Trace-Id"]) == 32


async def test_trace_id_of_an_existing_run_is_replaced() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        first = await client.post(
            "/messages", json=body(), headers=headers(**{"X-Trace-Id": "shared-1"})
        )
        second = await client.post(
            "/messages", json=body(), headers=headers("mgr-002", **{"X-Trace-Id": "shared-1"})
        )
    assert first.headers["X-Trace-Id"] == "shared-1"
    assert second.headers["X-Trace-Id"] != "shared-1"


@pytest.mark.parametrize(
    "payload",
    [
        body(message=""),
        body(message="x" * 4001),
        body(session_id="not-a-uuid"),
        body(customer_id="bad id"),
        body(unexpected="field"),
        {"schema_version": "1"},
    ],
)
async def test_invalid_body_is_400(payload: dict[str, object]) -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post("/messages", json=payload, headers=headers())
    assert response.status_code == 400
    assert response.json()["error_code"] == "INVALID_ARGS"
    assert rig.links.calls == []


async def test_invalid_json_is_400() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post("/messages", content=b"{oops", headers=headers())
    assert response.status_code == 400


async def test_body_with_the_limit_edge_is_accepted_when_valid() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        response = await client.post(
            "/messages", content=json.dumps(body(message="a" * 4000)).encode(), headers=headers()
        )
    assert response.status_code == 200
