"""Typed errors with stable codes. Messages are safe: no values, no causes, no secrets."""

from __future__ import annotations

from enum import StrEnum

from pydantic import ValidationError


class ErrorCode(StrEnum):
    # Codes of the Go MCP server (isError body).
    NOT_AUTHORIZED = "NOT_AUTHORIZED"
    NOT_FOUND = "NOT_FOUND"
    INVALID_ARGS = "INVALID_ARGS"
    STALE_CONTEXT = "STALE_CONTEXT"
    INTERNAL = "INTERNAL"
    # Python-only codes.
    MCP_TIMEOUT = "MCP_TIMEOUT"
    MCP_UNAVAILABLE = "MCP_UNAVAILABLE"
    TOOL_NOT_ALLOWED = "TOOL_NOT_ALLOWED"
    SESSION_CONFLICT = "SESSION_CONFLICT"
    SESSION_CUSTOMER_MISMATCH = "SESSION_CUSTOMER_MISMATCH"
    CONTRACT_VIOLATION = "CONTRACT_VIOLATION"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    LLM_BAD_RESPONSE = "LLM_BAD_RESPONSE"
    # HTTP layer (RF-09).
    UNAUTHENTICATED = "UNAUTHENTICATED"
    DB_UNAVAILABLE = "DB_UNAVAILABLE"


class AppError(Exception):
    """Base error. `code` is stable and may be logged; `message` never carries values."""

    def __init__(self, code: ErrorCode, message: str, trace_id: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.trace_id = trace_id

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.code.value}: {self.message})"


class SessionConflictError(AppError):
    """The stored `context_version` is not the expected one (ADR-003). Never retried."""

    def __init__(self, message: str = "session state was changed by another writer") -> None:
        super().__init__(ErrorCode.SESSION_CONFLICT, message)


class SessionCustomerMismatch(AppError):
    """The session belongs to another customer (the caller answers 403)."""

    def __init__(self, message: str = "session does not belong to this customer") -> None:
        super().__init__(ErrorCode.SESSION_CUSTOMER_MISMATCH, message)


class ToolNotAllowed(AppError):
    """A worker role asked for a tool outside its allowlist."""

    def __init__(self, message: str = "tool is not allowed for this role") -> None:
        super().__init__(ErrorCode.TOOL_NOT_ALLOWED, message)


class ConfigError(Exception):
    """Invalid environment configuration. Names the variables, never their values."""


def invalid_args_from(exc: ValidationError, trace_id: str | None = None) -> AppError:
    """Convert a Pydantic error into INVALID_ARGS naming only the offending fields."""
    fields = sorted({".".join(str(p) for p in e["loc"]) or "<root>" for e in exc.errors()})
    return AppError(ErrorCode.INVALID_ARGS, "invalid arguments: " + ", ".join(fields), trace_id)


def contract_violation_from(exc: ValidationError, trace_id: str | None = None) -> AppError:
    fields = sorted({".".join(str(p) for p in e["loc"]) or "<root>" for e in exc.errors()})
    return AppError(
        ErrorCode.CONTRACT_VIOLATION, "response does not match the contract: " + ", ".join(fields),
        trace_id,
    )
