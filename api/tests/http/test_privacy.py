"""Privacy (T5): no message text, key or database URL in events, bodies or logs (AC-17)."""

from __future__ import annotations

import io
import json

from app.errors import AppError, ErrorCode
from app.observability import FORBIDDEN_KEYS, CompositeObserver, InMemoryRunStore, JsonLinesObserver
from app.workflow import WorkflowRunner, build_graph
from tests.http.fakes import (
    DB_URL,
    FakeContextRunner,
    FakeDecisionRunner,
    SpyLinkChecker,
    body,
    client_for,
    headers,
    make_deps,
)

TEXT = "texto-confidencial-do-gerente-12345"


def keys_of(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_of(v)}
    if isinstance(value, list):
        return {k for v in value for k in keys_of(v)}
    return set()


async def test_events_and_logs_carry_no_message_text() -> None:
    stream = io.StringIO()
    store = InMemoryRunStore()
    observer = CompositeObserver(JsonLinesObserver(stream), store)
    log: list[str] = []
    context, decision = FakeContextRunner(log=log), FakeDecisionRunner(log=log)
    rig = make_deps(store=store, context=context, decision=decision)
    runner = WorkflowRunner(build_graph(context, decision, observer), observer)
    deps = rig.deps.__class__(**{**rig.deps.__dict__, "runner": runner, "observer": observer})
    from app.http import create_app

    async with client_for(create_app(deps)) as client:
        response = await client.post("/messages", json=body(message=TEXT), headers=headers())
        debug = await client.get(f"/debug/runs/{response.headers['X-Trace-Id']}", headers=headers())
    assert response.status_code == 200
    assert TEXT not in json.dumps([e.to_dict() for e in store.all_events()])
    assert TEXT not in stream.getvalue() and stream.getvalue().strip()
    assert TEXT not in debug.text


async def test_error_bodies_carry_no_values() -> None:
    cases = [
        make_deps(context=FakeContextRunner(error=AppError(ErrorCode.INTERNAL, TEXT))),
        make_deps(links=SpyLinkChecker(error=AppError(ErrorCode.DB_UNAVAILABLE, DB_URL))),
        make_deps(links=SpyLinkChecker(set())),
    ]
    for rig in cases:
        async with client_for(rig.app) as client:
            response = await client.post("/messages", json=body(message=TEXT), headers=headers())
        assert TEXT not in response.text and "secret-pw" not in response.text
        events = json.dumps([e.to_dict() for e in rig.deps.store.all_events()])
        assert TEXT not in events and "secret-pw" not in events


async def test_no_forbidden_keys_in_events() -> None:
    rig = make_deps()
    async with client_for(rig.app) as client:
        await client.post("/messages", json=body(message=TEXT), headers=headers())
    for event in rig.deps.store.all_events():
        assert not keys_of(event.data) & FORBIDDEN_KEYS
        assert event.dropped_keys == 0


async def test_key_and_database_url_never_in_output() -> None:
    rig = make_deps(env={"OPENROUTER_API_KEY": "sk-or-FAKEKEY", "LLM_MODEL": "m/x"})
    async with client_for(rig.app) as client:
        responses = [
            await client.post("/messages", json=body(), headers=headers()),
            await client.get("/healthz"),
            await client.get("/debug/metrics", headers=headers()),
        ]
    for response in responses:
        assert "sk-or-FAKEKEY" not in response.text and "secret-pw" not in response.text
    assert "sk-or-FAKEKEY" not in repr(rig.deps.settings)
    assert "secret-pw" not in json.dumps([e.to_dict() for e in rig.deps.store.all_events()])
