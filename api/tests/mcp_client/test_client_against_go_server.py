"""Hand-off tests: the Python client calls the real Go MCP server (needs `make up` and `make seed`)."""

from collections.abc import AsyncIterator

import pytest

from app.contracts import (
    CustomerContextRequest,
    ReadinessRequest,
    ReadinessStatus,
    SimulationRequest,
    SimulationStatus,
)
from app.errors import AppError, ErrorCode
from app.mcp_client import CallContext, McpClient, Role, SdkTransport

pytestmark = pytest.mark.integration


@pytest.fixture
async def mcp(env_file_values: dict[str, str]) -> AsyncIterator[McpClient]:
    endpoint = env_file_values["MCP_SERVER_URL"].rstrip("/") + "/mcp"
    yield McpClient(SdkTransport(endpoint), timeout_s=10.0, max_retries=1)


def ctx(role: Role, manager: str = "mgr-001", trace: str = "tr-go-1") -> CallContext:
    return CallContext(trace_id=trace, session_id="sess-py-1", manager_id=manager, role=role)


async def test_get_customer_context_cus001_success(mcp: McpClient) -> None:
    result = await mcp.get_customer_context(
        ctx(Role.CONTEXT), CustomerContextRequest(customer_id="cus-001")
    )
    assert result.customer.customer_id == "cus-001" and result.customer.journey_supported
    contract = result.contracts[0]
    assert contract.contract_id == "ctr-001" and contract.balance_cents == 1800000
    assert result.conditions.conditions_version == "v1"
    assert [c.condition_id for c in result.conditions.items] == ["cond-A", "cond-B"]


async def test_unlinked_manager_is_not_authorized(mcp: McpClient) -> None:
    with pytest.raises(AppError) as info:
        await mcp.get_customer_context(
            ctx(Role.CONTEXT, manager="mgr-002"), CustomerContextRequest(customer_id="cus-001")
        )
    assert info.value.code is ErrorCode.NOT_AUTHORIZED


async def test_readiness_cus001_is_ready(mcp: McpClient) -> None:
    result = await mcp.validate_decision_readiness(
        ctx(Role.DECISION),
        ReadinessRequest.model_validate({
            "customer_id": "cus-001", "context_version": 3, "conditions_version": "v1",
            "objective": "REDUCE_INSTALLMENT", "objective_confirmed": True,
            "monthly_capacity_cents": 120000, "capacity_confirmed": True,
        }),
    )
    assert result.status is ReadinessStatus.READY
    assert result.resolved_contract_id == "ctr-001" and result.context_version == 3
    assert not result.blockers


async def test_simulation_reference_case(mcp: McpClient) -> None:
    result = await mcp.simulate_renegotiation(
        ctx(Role.DECISION),
        SimulationRequest.model_validate({
            "customer_id": "cus-001", "context_version": 3, "contract_id": "ctr-001",
            "conditions_version": "v1", "objective": "REDUCE_INSTALLMENT",
            "monthly_capacity_cents": 120000,
        }),
    )
    assert result.status is SimulationStatus.SUCCESS
    a, b = result.scenarios
    assert (a.installment_cents, a.total_cents, a.fits_capacity) == (165000, 1980000, False)
    assert (b.installment_cents, b.total_cents, b.fits_capacity) == (97500, 2340000, True)
