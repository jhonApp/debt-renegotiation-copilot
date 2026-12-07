"""Which worker may call which Go tool (least privilege, ADR-002 and ADR-008)."""

from __future__ import annotations

from enum import StrEnum

from app.errors import ToolNotAllowed

GET_CUSTOMER_CONTEXT = "get_customer_context"
VALIDATE_DECISION_READINESS = "validate_decision_readiness"
SIMULATE_RENEGOTIATION = "simulate_renegotiation"


class Role(StrEnum):
    CONTEXT = "CONTEXT"  # Context Intelligence worker
    DECISION = "DECISION"  # Decision Worker


class ToolAllowlist:
    def __init__(self, rules: dict[Role, frozenset[str]] | None = None) -> None:
        self._rules = rules if rules is not None else {
            Role.CONTEXT: frozenset({GET_CUSTOMER_CONTEXT}),
            Role.DECISION: frozenset({VALIDATE_DECISION_READINESS, SIMULATE_RENEGOTIATION}),
        }

    def allowed_tools(self, role: Role) -> frozenset[str]:
        return self._rules.get(role, frozenset())

    def is_allowed(self, role: Role, tool: str) -> bool:
        return tool in self.allowed_tools(role)

    def check(self, role: Role, tool: str) -> None:
        """Raise ToolNotAllowed, before any I/O, when the role may not call the tool."""
        if not self.is_allowed(role, tool):
            raise ToolNotAllowed
