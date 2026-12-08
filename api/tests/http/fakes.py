"""Fakes and spies of the RF-09 tests: fake workers, a link checker and call counters."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx
from fastapi import FastAPI

from app.config import load_settings
from app.contracts import DecisionResponse, MessageRequest, ReadinessStatus
from app.decision.response import build_response
from app.errors import AppError
from app.http import Deps, create_app
from app.mcp_client import CallContext
from app.observability import InMemoryRunStore
from app.session import SessionRecord
from app.workflow import WorkflowRunner, build_graph
from tests.decision.states import make_state, readiness_result, simulation_result

SESSION = UUID("5b7f3c1e-0d52-4a8e-9a47-6c2f8b1d9e10")


def record_for(request: MessageRequest, version: int = 1, manager_id: str = "mgr-001") -> SessionRecord:
    state = make_state(request.customer_id, version=version)
    return SessionRecord(request.session_id, request.customer_id, manager_id, version, state)


def decision_for(record: SessionRecord, status: str = "READY") -> DecisionResponse:
    """A valid response for the record; READY carries a simulation."""
    version = record.context_version
    readiness = readiness_result(status, version=version)
    simulation = simulation_result(version=version) if status == "READY" else None
    state = record.state.model_copy(update={"session_id": record.session_id})
    response = build_response(state, readiness, simulation=simulation)
    assert response.readiness.status is ReadinessStatus(status)
    return response


class FakeContextRunner:
    """Satisfies `ContextRunner`: returns a record for the request or raises a scripted error."""

    def __init__(
        self, *, error: Exception | None = None, log: list[str] | None = None, version: int = 1
    ) -> None:
        self.error = error
        self.log = log if log is not None else []
        self.version = version
        self.calls: list[tuple[CallContext, MessageRequest]] = []

    async def run(self, call_ctx: CallContext, request: MessageRequest) -> SessionRecord:
        self.calls.append((call_ctx, request))
        self.log.append("context")
        if self.error is not None:
            raise self.error
        return record_for(request, self.version, call_ctx.manager_id)


class FakeDecisionRunner:
    """Satisfies `DecisionRunner`: answers with a valid response for the record it receives."""

    def __init__(
        self, status: str = "READY", *, error: Exception | None = None,
        log: list[str] | None = None,
    ) -> None:
        self.status = status
        self.error = error
        self.log = log if log is not None else []
        self.calls: list[tuple[CallContext, SessionRecord]] = []

    async def run(self, ctx: CallContext, record: SessionRecord) -> DecisionResponse:
        self.calls.append((ctx, record))
        self.log.append("decision")
        if self.error is not None:
            raise self.error
        return decision_for(record, self.status)


def app_error(code: str = "INTERNAL") -> AppError:
    from app.errors import ErrorCode

    return AppError(ErrorCode(code), "boom with a secret value")


# ------------------------------------------------------------------ HTTP test support

DB_URL = "postgresql://app_rw:secret-pw@localhost:5432/db"
MESSAGE = "Quero diminuir a parcela, consigo pagar 1200 por mes."


class SpyLinkChecker:
    """Satisfies `LinkChecker` over a set of (manager, customer) pairs and counts calls."""

    def __init__(
        self, links: set[tuple[str, str]] | None = None, *, error: Exception | None = None,
        log: list[str] | None = None,
    ) -> None:
        self.links = links if links is not None else {("mgr-001", "cus-001")}
        self.error = error
        self.log = log if log is not None else []
        self.calls: list[tuple[str, str]] = []

    async def is_linked(self, manager_id: str, customer_id: str) -> bool:
        self.calls.append((manager_id, customer_id))
        self.log.append("link")
        if self.error is not None:
            raise self.error
        return (manager_id, customer_id) in self.links


class FakeLifecycle:
    def __init__(self, name: str, log: list[str]) -> None:
        self.name, self.log = name, log

    async def open(self) -> None:
        self.log.append(f"open:{self.name}")

    async def close(self) -> None:
        self.log.append(f"close:{self.name}")


@dataclass
class Rig:
    deps: Deps
    links: SpyLinkChecker
    context: FakeContextRunner
    decision: FakeDecisionRunner
    log: list[str]

    @property
    def app(self) -> FastAPI:
        return create_app(self.deps)


def make_deps(
    *,
    links: SpyLinkChecker | None = None,
    context: FakeContextRunner | None = None,
    decision: FakeDecisionRunner | None = None,
    env: dict[str, str] | None = None,
    store: InMemoryRunStore | None = None,
    llm_configured: bool = False,
    bootstrap: Any = None,
    lifecycle: Sequence[Any] = (),
) -> Rig:
    """Deps over fake workers: the real graph, runner and store, no network and no database."""
    log: list[str] = []
    links = links if links is not None else SpyLinkChecker(log=log)
    links.log = log
    context = context if context is not None else FakeContextRunner(log=log)
    context.log = log
    decision = decision if decision is not None else FakeDecisionRunner(log=log)
    decision.log = log
    store = store if store is not None else InMemoryRunStore()
    runner = WorkflowRunner(build_graph(context, decision, store), store)
    deps = Deps(
        settings=load_settings({"DATABASE_URL": DB_URL, **(env or {})}), runner=runner,
        links=links, store=store, bootstrap=bootstrap, lifecycle=tuple(lifecycle),
        llm_configured=llm_configured, observer=store,
    )
    return Rig(deps, links, context, decision, log)


def client_for(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )


def body(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": "1", "session_id": str(SESSION), "customer_id": "cus-001",
        "message": MESSAGE,
    }
    base.update(over)
    return base


def headers(manager: str | None = "mgr-001", **extra: str) -> dict[str, str]:
    out = dict(extra)
    if manager is not None:
        out["X-Manager-Id"] = manager
    return out
