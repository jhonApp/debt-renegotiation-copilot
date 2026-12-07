"""Hand-off tests: the worker against the real Go server and the real `sessions` table.

Needs the compose stack and the seed (`make up`, `bash db/seed.sh`). Customers and managers are
the seed of RF-01: cus-001..005, mgr-001 (linked to all) and mgr-002 (linked to none).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest

from app.contracts import (
    CustomerContextRequest,
    ReadinessRequest,
    ReadinessResult,
    ReadinessStatus,
    SimulationRequest,
    SimulationResult,
    SimulationStatus,
    ValidatedContextState,
)
from app.decision import DecisionWorker
from app.errors import SessionConflictError
from app.mcp_client import CallContext, McpClient, Role, SdkTransport
from app.observability import InMemoryRunStore
from app.session import PostgresSessionRepository, SessionRecord
from tests.decision.states import income_conflict_state, make_state, missing_capacity_state

pytestmark = pytest.mark.integration
MANAGER = "mgr-001"


class CountingMcp:
    """Delegates to the real client and counts the calls the worker makes."""

    def __init__(self, inner: McpClient) -> None:
        self._inner = inner
        self.calls: list[str] = []

    async def validate_decision_readiness(
        self, ctx: CallContext, req: ReadinessRequest
    ) -> ReadinessResult:
        self.calls.append("validate_decision_readiness")
        return await self._inner.validate_decision_readiness(ctx, req)

    async def simulate_renegotiation(
        self, ctx: CallContext, req: SimulationRequest
    ) -> SimulationResult:
        self.calls.append("simulate_renegotiation")
        return await self._inner.simulate_renegotiation(ctx, req)


@pytest.fixture
async def client(env_file_values: dict[str, str]) -> McpClient:
    endpoint = env_file_values["MCP_SERVER_URL"].rstrip("/") + "/mcp"
    return McpClient(SdkTransport(endpoint), timeout_s=10.0, max_retries=1)


@pytest.fixture
async def repo(env_file_values: dict[str, str]) -> AsyncIterator[PostgresSessionRepository]:
    repository = PostgresSessionRepository(env_file_values["DATABASE_URL"], timeout_s=5.0)
    await repository.open()
    yield repository
    await repository.close()


def call_ctx(session_id: uuid.UUID, role: Role = Role.DECISION, manager: str = MANAGER) -> CallContext:
    return CallContext(trace_id=f"tr-rf08-{session_id.hex[:8]}", session_id=str(session_id),
                       manager_id=manager, role=role)


async def real_conditions_version(client: McpClient, customer: str, sid: uuid.UUID) -> str:
    """The `conditions_version` RF-07 will copy: read from the real RF-02 tool."""
    context = await client.get_customer_context(
        call_ctx(sid, Role.CONTEXT), CustomerContextRequest(customer_id=customer)
    )
    return context.conditions.conditions_version


async def saved_record(
    repo: PostgresSessionRepository, state: ValidatedContextState, manager: str = MANAGER
) -> SessionRecord:
    """Save the state through the real repository and return the stored record (version 1)."""
    empty = await repo.load(state.session_id, state.customer_id, manager)
    return await repo.save(empty, state)


def case(state: ValidatedContextState, sid: uuid.UUID, conditions: str) -> ValidatedContextState:
    facts = [f if f.field != "conditions_version" else f.model_copy(update={"value": conditions})
             for f in state.facts]
    return state.model_copy(update={"session_id": sid, "facts": facts})


async def run_case(
    client: McpClient, repo: PostgresSessionRepository, customer: str, **state_kwargs: Any
) -> tuple[Any, SessionRecord, CountingMcp, uuid.UUID]:
    sid = uuid.uuid4()
    conditions = await real_conditions_version(client, customer, sid)
    builder = {"cus-002": missing_capacity_state, "cus-003": income_conflict_state}.get(customer)
    state = builder(**state_kwargs) if builder else make_state(customer, **state_kwargs)
    record = await saved_record(repo, case(state, sid, conditions))
    mcp = CountingMcp(client)
    response = await DecisionWorker(mcp, repo).run(call_ctx(sid), record)
    return response, record, mcp, sid


async def test_cus001_ready_and_simulation_success(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    response, record, mcp, _ = await run_case(client, repo, "cus-001")
    assert mcp.calls == ["validate_decision_readiness", "simulate_renegotiation"]
    assert response.readiness.status is ReadinessStatus.READY
    assert response.readiness.resolved_contract_id == "ctr-001"
    assert response.simulation is not None and response.errors == []
    assert response.simulation.status is SimulationStatus.SUCCESS
    assert response.simulation.contract_id == "ctr-001"
    assert response.simulation.context_version == record.context_version == 1
    a, b = response.simulation.scenarios
    assert (a.installment_cents, a.fits_capacity) == (165000, False)
    assert (b.installment_cents, b.fits_capacity) == (97500, True)


async def test_cus002_missing_capacity_gives_capacity_topic(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    response, _, mcp, _ = await run_case(client, repo, "cus-002")
    assert mcp.calls == ["validate_decision_readiness"]
    assert response.readiness.status is ReadinessStatus.NOT_READY
    (topic,) = response.investigation_topics
    assert topic.code == "monthly_payment_capacity" and topic.question.endswith("?")
    assert topic.blocker_refs and response.simulation is None


async def test_cus003_income_conflict_gives_clarification_topic(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    response, _, mcp, _ = await run_case(client, repo, "cus-003")
    assert mcp.calls == ["validate_decision_readiness"]
    assert response.readiness.status is ReadinessStatus.NOT_READY
    assert [t.code for t in response.investigation_topics] == ["declared_monthly_income"]
    assert response.simulation is None


async def test_cus004_stale_balance_preserves_refresh_system(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    response, _, mcp, _ = await run_case(client, repo, "cus-004")
    assert mcp.calls == ["validate_decision_readiness"]
    assert response.readiness.status is ReadinessStatus.NOT_READY
    assert response.investigation_topics == []
    (pending,) = response.pending_blockers
    assert (pending.field, pending.resolution.value, pending.type.value) == (
        "balance", "REFRESH_SYSTEM", "STALE_DATA")


async def test_cus004_second_run_requeries(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    response, record, mcp, sid = await run_case(client, repo, "cus-004")
    again = await DecisionWorker(mcp, repo).run(call_ctx(sid), record)
    assert mcp.calls == ["validate_decision_readiness"] * 2  # the system is asked again
    assert again == response


async def test_cus005_unsupported_human_referral(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    response, _, mcp, _ = await run_case(client, repo, "cus-005")
    assert mcp.calls == ["validate_decision_readiness"]
    assert response.readiness.status is ReadinessStatus.UNSUPPORTED
    assert response.investigation_topics == [] and response.simulation is None
    assert [e.code for e in response.errors] == ["HUMAN_REFERRAL"]


async def test_unlinked_manager_gets_controlled_failure(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    sid = uuid.uuid4()
    state = case(make_state("cus-001"), sid, "v1")
    record = await saved_record(repo, state, manager="mgr-002")
    mcp = CountingMcp(client)
    response = await DecisionWorker(mcp, repo).run(call_ctx(sid, manager="mgr-002"), record)
    assert mcp.calls == ["validate_decision_readiness"]
    assert response.readiness.status is ReadinessStatus.ERROR
    assert [e.code for e in response.errors] == ["NOT_AUTHORIZED"]
    assert response.simulation is None and response.investigation_topics == []


async def test_decision_persisted_and_readable_by_session_repository(
    client: McpClient, repo: PostgresSessionRepository
) -> None:
    store = InMemoryRunStore()
    response, record, _, sid = await run_case(client, repo, "cus-001")
    loaded = await repo.load(sid, "cus-001", MANAGER)
    assert loaded.decision == response and loaded.context_version == record.context_version
    # a second writer with a stale version must not overwrite it
    mcp = CountingMcp(client)
    newer = await repo.save(loaded, loaded.state)
    stale = SessionRecord(sid, "cus-001", MANAGER, record.context_version, record.state)
    with pytest.raises(SessionConflictError):
        await DecisionWorker(mcp, repo, store).run(call_ctx(sid), stale)
    assert (await repo.load(sid, "cus-001", MANAGER)).context_version == newer.context_version
