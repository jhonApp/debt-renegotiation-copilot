"""Data types passed between the steps of the Context Intelligence worker (spec Section 4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from app.contracts import AnalysisOutput, Fact


@dataclass(frozen=True)
class UntrustedBlock:
    """Text that must never be read as an instruction: the manager message or a RAG chunk."""

    kind: Literal["message", "document"]
    ref: str  # `msg-N` or the `doc_id`
    text: str
    score: float | None = None


@dataclass(frozen=True)
class ContextBundle:
    """Step 4 output: official MCP facts plus the untrusted blocks for the model."""

    msg_ref: str
    mcp_facts: list[Fact]
    contract_ids: frozenset[str]
    blocks: list[UntrustedBlock]  # the message block first, then documents by score
    redact_terms: tuple[str, ...] = ()  # identifiers scrubbed from every block
    redact_doc_terms: tuple[str, ...] = ()  # contract ids: scrubbed from documents only, because
    # the manager may name the contract in the message (the `contract_id` fact needs it)
    mcp_ok: bool = False


@dataclass(frozen=True)
class ValidationReport:
    """Step 5 output: deterministic counts, never blocking."""

    missing: int
    stale: int
    conflict: int


@dataclass(frozen=True)
class GuardedInput:
    """Step 6 output: the prompt text and what the guardrails did, counts only."""

    msg_ref: str
    user: str
    message_text: str  # the (possibly truncated) message the model saw, for money grounding
    kept_doc_ids: list[str]
    removed_doc_ids: list[str] = field(default_factory=list)
    message_chars: int = 0
    truncated: bool = False
    message_flagged: bool = False
    chunks_in: int = 0
    chunks_removed: int = 0
    chunks_budget_dropped: int = 0
    blocks: int = 0
    budget_chars: int = 0


@dataclass(frozen=True)
class GuardrailVerdict:
    """Step 8 output for one attempt. `error_codes` never carry values or text."""

    accepted: bool
    output: AnalysisOutput | None
    error_codes: list[str] = field(default_factory=list)
    schema_valid: bool = True
    invalid_evidence_refs: int = 0
    unsupported_financial_values: int = 0
    disallowed_fields: int = 0
    llm_conflicts_ignored: int = 0
