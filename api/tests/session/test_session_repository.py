"""Integration tests: real Postgres through the app_rw role (needs `make up` and `make seed`)."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from uuid import UUID

import pytest

from app.contracts import DecisionResponse, ValidatedContextState
from app.errors import ErrorCode, SessionConflictError, SessionCustomerMismatch
from app.observability import InMemoryRunStore
from app.session import PostgresSessionRepository, SessionRecord

pytestmark = pytest.mark.integration

CUSTOMER, MANAGER = "cus-001", "mgr-001"


@pytest.fixture
async def store() -> InMemoryRunStore:
    return InMemoryRunStore()


@pytest.fixture
async def repo(
    env_file_values: dict[str, str], store: InMemoryRunStore
) -> AsyncIterator[PostgresSessionRepository]:
    repository = PostgresSessionRepository(
        env_file_values["DATABASE_URL"], timeout_s=5.0, observer=store
    )
    await repository.open()
    yield repository
    await repository.close()


def state_for(session_id: UUID, **over: object) -> ValidatedContextState:
    return ValidatedContextState.model_validate({
        "session_id": str(session_id), "customer_id": CUSTOMER, "context_version": 0,
        "facts": [{"field": "monthly_payment_capacity", "value": 120000,
                   "source": "conversation", "confirmed": True}],
        **over,
    })


def decision_for(session_id: UUID, version: int) -> DecisionResponse:
    return DecisionResponse.model_validate({
        "session_id": str(session_id), "context_version": version,
        "readiness": {
            "schema_version": "1", "status": "NOT_READY", "context_version": version,
            "resolved_contract_id": None, "rules": [], "blockers": [], "errors": [],
        },
    })


async def test_load_new_session_returns_empty_state_v0(repo: PostgresSessionRepository) -> None:
    sid = uuid.uuid4()
    record = await repo.load(sid, CUSTOMER, MANAGER, trace_id="tr-load-new")
    assert record.context_version == 0
    assert record.state.context_version == 0 and record.state.facts == []
    assert record.decision is None
    again = await repo.load(sid, CUSTOMER, MANAGER)
    assert again.context_version == 0  # loading does not persist anything


async def test_first_save_creates_version_1(repo: PostgresSessionRepository) -> None:
    sid = uuid.uuid4()
    empty = await repo.load(sid, CUSTOMER, MANAGER)
    saved = await repo.save(empty, state_for(sid))
    assert saved.context_version == 1 and saved.state.context_version == 1
    loaded = await repo.load(sid, CUSTOMER, MANAGER)
    assert loaded.context_version == 1 and loaded.state == saved.state


async def test_save_increments_version_and_roundtrips_state(
    repo: PostgresSessionRepository, store: InMemoryRunStore
) -> None:
    sid = uuid.uuid4()
    v1 = await repo.save(await repo.load(sid, CUSTOMER, MANAGER), state_for(sid))
    rich = state_for(
        sid,
        intent={"type": "REDUCE_INSTALLMENT", "evidence_refs": ["msg-1"]},
        conflicts=[{"field": "declared_monthly_income", "sources": ["conversation", "mcp"],
                    "blocking": True}],
        gaps=[{"field": "renegotiation_objective"}],
        sources={"mcp_as_of": "2026-12-07T11:00:00Z", "rag_doc_ids": ["doc-004"]},
    )
    v2 = await repo.save(v1, rich, trace_id="tr-save-2")
    assert v2.context_version == 2
    loaded = await repo.load(sid, CUSTOMER, MANAGER)
    assert loaded.context_version == 2
    assert loaded.state == rich.model_copy(update={"context_version": 2})
    events = store.get_run("tr-save-2")
    assert events is not None and events[0].event == "session.save"
    assert events[0].data["version_before"] == 1 and events[0].data["version_after"] == 2
    assert events[0].session_id == str(sid) and events[0].component == "python"


async def test_save_decision_persists(repo: PostgresSessionRepository) -> None:
    sid = uuid.uuid4()
    v1 = await repo.save(await repo.load(sid, CUSTOMER, MANAGER), state_for(sid))
    await repo.save_decision(sid, 1, decision_for(sid, 1))
    loaded = await repo.load(sid, CUSTOMER, MANAGER)
    assert loaded.context_version == v1.context_version == 1  # the version does not change
    assert loaded.decision == decision_for(sid, 1)
    with pytest.raises(SessionConflictError):
        await repo.save_decision(sid, 7, decision_for(sid, 7))


async def test_stale_version_conflict_keeps_last_valid_state(
    repo: PostgresSessionRepository, store: InMemoryRunStore
) -> None:
    sid = uuid.uuid4()
    v1 = await repo.save(await repo.load(sid, CUSTOMER, MANAGER), state_for(sid))
    v2 = await repo.save(v1, state_for(sid, gaps=[{"field": "a"}]))
    with pytest.raises(SessionConflictError) as info:
        await repo.save(v1, state_for(sid, gaps=[{"field": "stale-writer"}]), trace_id="tr-conflict")
    assert info.value.code is ErrorCode.SESSION_CONFLICT
    loaded = await repo.load(sid, CUSTOMER, MANAGER)
    assert loaded.context_version == 2 and loaded.state == v2.state
    event = (store.get_run("tr-conflict") or [])[0]
    assert event.status == "error" and event.data["conflict"] is True
    assert event.error_code == "SESSION_CONFLICT"


async def test_concurrent_saves_one_wins_one_conflicts(repo: PostgresSessionRepository) -> None:
    sid = uuid.uuid4()
    v1 = await repo.save(await repo.load(sid, CUSTOMER, MANAGER), state_for(sid))
    results = await asyncio.gather(
        repo.save(v1, state_for(sid, gaps=[{"field": "writer-a"}])),
        repo.save(v1, state_for(sid, gaps=[{"field": "writer-b"}])),
        return_exceptions=True,
    )
    wins = [r for r in results if isinstance(r, SessionRecord)]
    conflicts = [r for r in results if isinstance(r, SessionConflictError)]
    assert len(wins) == 1 and len(conflicts) == 1
    loaded = await repo.load(sid, CUSTOMER, MANAGER)
    assert loaded.context_version == 2 and loaded.state == wins[0].state


async def test_concurrent_first_insert_one_wins(repo: PostgresSessionRepository) -> None:
    sid = uuid.uuid4()
    empty = await repo.load(sid, CUSTOMER, MANAGER)
    results = await asyncio.gather(
        repo.save(empty, state_for(sid, gaps=[{"field": "writer-a"}])),
        repo.save(empty, state_for(sid, gaps=[{"field": "writer-b"}])),
        return_exceptions=True,
    )
    assert sum(isinstance(r, SessionRecord) for r in results) == 1
    assert sum(isinstance(r, SessionConflictError) for r in results) == 1
    assert (await repo.load(sid, CUSTOMER, MANAGER)).context_version == 1


async def test_load_rejects_session_of_another_customer(
    repo: PostgresSessionRepository, store: InMemoryRunStore
) -> None:
    sid = uuid.uuid4()
    await repo.save(await repo.load(sid, CUSTOMER, MANAGER), state_for(sid))
    with pytest.raises(SessionCustomerMismatch) as info:
        await repo.load(sid, "cus-002", MANAGER, trace_id="tr-mismatch")
    assert info.value.code is ErrorCode.SESSION_CUSTOMER_MISMATCH
    event = (store.get_run("tr-mismatch") or [])[0]
    assert event.status == "error" and event.error_code == "SESSION_CUSTOMER_MISMATCH"
