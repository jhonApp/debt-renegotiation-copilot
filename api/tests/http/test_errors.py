"""Error mapping: one body shape and fixed safe messages (AC-8, AC-9)."""

from __future__ import annotations

import httpx
import pytest

from app.errors import AppError, ErrorCode, SessionConflictError, SessionCustomerMismatch
from tests.http.fakes import (
    FakeContextRunner,
    FakeDecisionRunner,
    SpyLinkChecker,
    body,
    client_for,
    headers,
    make_deps,
)

SECRET = "postgresql://app_rw:secret-pw@db/x SELECT * stack Traceback"


async def post(rig, **kw) -> httpx.Response:  # type: ignore[no-untyped-def]
    async with client_for(rig.app) as client:
        return await client.post("/messages", json=kw.get("json", body()), headers=headers())


def shape_ok(response: httpx.Response) -> dict[str, str]:
    data = response.json()
    assert set(data) == {"error_code", "message", "trace_id"}
    assert data["trace_id"] == response.headers["X-Trace-Id"]
    return data  # type: ignore[no-any-return]


async def test_session_customer_mismatch_is_403() -> None:
    rig = make_deps(context=FakeContextRunner(error=SessionCustomerMismatch()))
    response = await post(rig)
    data = shape_ok(response)
    assert response.status_code == 403
    assert (data["error_code"], data["message"]) == ("SESSION_CUSTOMER_MISMATCH", "not authorized")
    assert rig.decision.calls == []


async def test_session_conflict_is_409() -> None:
    rig = make_deps(decision=FakeDecisionRunner(error=SessionConflictError()))
    response = await post(rig)
    assert response.status_code == 409
    assert shape_ok(response)["error_code"] == "SESSION_CONFLICT"
    end = (rig.deps.store.get_run(response.headers["X-Trace-Id"]) or [])[-1]
    assert (end.event, end.status, end.error_code) == ("run.end", "error", "SESSION_CONFLICT")


async def test_database_down_at_link_check_is_503() -> None:
    err = AppError(ErrorCode.DB_UNAVAILABLE, f"cannot connect {SECRET}")
    rig = make_deps(links=SpyLinkChecker(error=err))
    response = await post(rig)
    assert response.status_code == 503
    assert shape_ok(response)["error_code"] == "DB_UNAVAILABLE"
    assert rig.context.calls == []
    run = rig.deps.store.get_run(response.headers["X-Trace-Id"]) or []
    assert [(e.event, e.status, e.error_code) for e in run] == [
        ("authz.check", "error", "DB_UNAVAILABLE")
    ]


async def test_invalid_body_is_400_not_422() -> None:
    rig = make_deps()
    response = await post(rig, json={"nope": 1})
    assert response.status_code == 400
    assert shape_ok(response)["error_code"] == "INVALID_ARGS"


async def test_oversize_body_is_400() -> None:
    rig = make_deps()
    payload = body(message="a" * 70_000)
    response = await post(rig, json=payload)
    assert response.status_code == 400
    assert shape_ok(response)["error_code"] == "INVALID_ARGS"
    assert rig.links.calls == []


async def test_oversize_chunked_body_without_length_is_400() -> None:
    rig = make_deps()

    async def chunks():  # type: ignore[no-untyped-def]
        for _ in range(80):
            yield b"a" * 1024

    async with client_for(rig.app) as client:
        response = await client.post("/messages", content=chunks(), headers=headers())
    assert response.status_code == 400


async def test_unexpected_exception_is_500_without_details() -> None:
    rig = make_deps(context=FakeContextRunner(error=ValueError(SECRET)))
    response = await post(rig)
    data = shape_ok(response)
    assert response.status_code == 500
    assert (data["error_code"], data["message"]) == ("INTERNAL", "internal error")
    assert "secret-pw" not in response.text and "Traceback" not in response.text


@pytest.mark.parametrize(
    "code", ["MCP_UNAVAILABLE", "CONTRACT_VIOLATION", "LLM_TIMEOUT", "INTERNAL", "TOOL_NOT_ALLOWED"]
)
async def test_other_app_errors_are_500_internal(code: str) -> None:
    rig = make_deps(context=FakeContextRunner(error=AppError(ErrorCode(code), SECRET)))
    response = await post(rig)
    assert response.status_code == 500
    assert shape_ok(response)["error_code"] == "INTERNAL"
    assert "secret-pw" not in response.text


async def test_every_error_has_the_same_body_shape() -> None:
    cases = [
        (make_deps(), {"json": {"x": 1}}, 400),
        (make_deps(context=FakeContextRunner(error=SessionConflictError())), {}, 409),
        (make_deps(links=SpyLinkChecker(set())), {}, 403),
        (make_deps(context=FakeContextRunner(error=RuntimeError("x"))), {}, 500),
    ]
    for rig, kw, status in cases:
        response = await post(rig, **kw)
        assert response.status_code == status
        shape_ok(response)
    async with client_for(make_deps().app) as client:
        no_auth = await client.post("/messages", json=body())
        missing = await client.get("/nowhere", headers=headers())
    assert no_auth.status_code == 401 and shape_ok(no_auth)["error_code"] == "UNAUTHENTICATED"
    assert missing.status_code == 404 and shape_ok(missing)["error_code"] == "NOT_FOUND"


async def test_messages_are_fixed_texts() -> None:
    from app.http.errors import MESSAGES

    texts = set(MESSAGES.values())
    assert texts == {
        "invalid arguments", "authentication required", "not authorized", "not found",
        "session was changed by another request", "internal error", "database unavailable",
    }
    rig = make_deps(context=FakeContextRunner(error=AppError(ErrorCode.NOT_AUTHORIZED, SECRET)))
    response = await post(rig)
    assert response.json()["message"] in texts
