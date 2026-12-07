import pytest

from app.errors import ErrorCode, ToolNotAllowed
from app.mcp_client import (
    GET_CUSTOMER_CONTEXT,
    SIMULATE_RENEGOTIATION,
    VALIDATE_DECISION_READINESS,
    Role,
    ToolAllowlist,
)

ALL_TOOLS = {GET_CUSTOMER_CONTEXT, VALIDATE_DECISION_READINESS, SIMULATE_RENEGOTIATION}


def test_context_role_allows_only_get_customer_context() -> None:
    allow = ToolAllowlist()
    assert allow.allowed_tools(Role.CONTEXT) == {GET_CUSTOMER_CONTEXT}
    allow.check(Role.CONTEXT, GET_CUSTOMER_CONTEXT)
    for tool in ALL_TOOLS - {GET_CUSTOMER_CONTEXT}:
        with pytest.raises(ToolNotAllowed) as info:
            allow.check(Role.CONTEXT, tool)
        assert info.value.code is ErrorCode.TOOL_NOT_ALLOWED


def test_decision_role_allows_readiness_and_simulation() -> None:
    allow = ToolAllowlist()
    assert allow.allowed_tools(Role.DECISION) == {
        VALIDATE_DECISION_READINESS,
        SIMULATE_RENEGOTIATION,
    }
    allow.check(Role.DECISION, VALIDATE_DECISION_READINESS)
    allow.check(Role.DECISION, SIMULATE_RENEGOTIATION)
    with pytest.raises(ToolNotAllowed):
        allow.check(Role.DECISION, GET_CUSTOMER_CONTEXT)


def test_unknown_tool_and_unknown_role_are_denied() -> None:
    allow = ToolAllowlist()
    with pytest.raises(ToolNotAllowed):
        allow.check(Role.DECISION, "drop_database")
    assert not allow.is_allowed(Role.CONTEXT, "")
    assert ToolAllowlist({}).allowed_tools(Role.CONTEXT) == frozenset()
