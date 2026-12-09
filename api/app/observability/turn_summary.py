"""Input and output objects of each trace observation, and the redaction they go through.

Every observation gets a structured summary (counts, codes, flags). Text only appears with
`LOG_PAYLOADS=true`, and always through `clean`: forbidden keys are dropped, manager and customer
ids are pseudonymized, and the result is re-checked before it leaves the process (ADR-019).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from enum import Enum
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from app.observability.events import FORBIDDEN_KEYS, Event, sanitize
from app.observability.trace_context import pseudonym

if TYPE_CHECKING:
    from app.observability.turn_bag import TurnBag

PSEUDONYMIZED_KEYS = frozenset({"manager_id", "customer_id"})
_DOCUMENT_BLOCK = re.compile(
    r'<untrusted_document ref="([^"]*)">.*?</untrusted_document>', re.DOTALL
)


def strip_documents(text: str | None) -> str | None:
    """Drop the retrieved document text from a prompt: only the block's reference stays."""
    if text is None:
        return None
    return _DOCUMENT_BLOCK.sub(_omit, text)


def _omit(match: re.Match[str]) -> str:
    return f'<untrusted_document ref="{match.group(1)}">[text omitted]</untrusted_document>'


def to_plain(value: object) -> Any:
    """JSON-friendly copy: models to dicts, enums to values, unknown objects to their type name."""
    if isinstance(value, BaseModel):
        return to_plain(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {str(k): to_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [to_plain(v) for v in value]
    if isinstance(value, Enum):
        return to_plain(value.value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return f"<{type(value).__name__}>"


def _pseudonymize(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: pseudonym(v) if k in PSEUDONYMIZED_KEYS and isinstance(v, str) else _pseudonymize(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_pseudonymize(v) for v in value]
    return value


def find_forbidden(value: Any) -> list[str]:
    """Forbidden keys still present at any depth (used as the last check before export)."""
    found: list[str] = []
    if isinstance(value, dict):
        for key, inner in value.items():
            if key in FORBIDDEN_KEYS:
                found.append(key)
            found.extend(find_forbidden(inner))
    elif isinstance(value, list):
        for inner in value:
            found.extend(find_forbidden(inner))
    return found


def clean(value: object) -> Any:
    """Sanitized, pseudonymized plain copy of `value`; raises if a forbidden key survives."""
    plain = to_plain(value)
    if isinstance(plain, dict):
        plain, _ = sanitize(plain)
    elif isinstance(plain, list):
        plain = [sanitize(v)[0] if isinstance(v, dict) else v for v in plain]
    plain = _pseudonymize(plain)
    if find_forbidden(plain):
        raise ValueError("forbidden key in trace payload")
    return plain


def mcp_io(
    event: Event, note: tuple[Any, Any] | None, include_payloads: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    data = event.data
    inp: dict[str, Any] = {"tool": data.get("tool")}
    out: dict[str, Any] = {
        "status": event.status, "retries": data.get("retries"), "error_code": event.error_code,
    }
    if include_payloads and note is not None:
        inp["request"] = note[0]  # `clean` runs once, when the tree is flattened
        if note[1] is not None:
            out["response"] = note[1]
    return inp, out


def rag_io(
    event: Event, note: tuple[Any, Any] | None, include_payloads: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    data = event.data
    inp: dict[str, Any] = {"top_k": data.get("top_k"), "scope": data.get("scope")}
    out: dict[str, Any] = {
        "doc_ids": data.get("doc_ids"), "scores": data.get("scores"), "empty": data.get("empty"),
    }
    if include_payloads and note is not None:
        inp["query"] = note[0] if isinstance(note[0], str) else None
    return inp, out


def analyzer_io(event: Event) -> tuple[dict[str, Any], dict[str, Any]]:
    data = event.data
    inp = {
        "provider": data.get("provider"), "model": data.get("model"),
        "prompt_version": data.get("prompt_version"), "attempt": data.get("attempt"),
    }
    out = {
        "status": event.status, "stop_reason": data.get("stop_reason"),
        "input_tokens": data.get("input_tokens"), "output_tokens": data.get("output_tokens"),
        "error_code": event.error_code,
    }
    return inp, out


def generic_io(event: Event) -> tuple[dict[str, Any], dict[str, Any]]:
    """Event data as is: it already carries counts, codes and flags only."""
    return {"step": event.step}, dict(event.data)


def root_input(
    *, message_chars: int | None, customer: str | None, session: str | None,
    message: str | None,
) -> dict[str, Any]:
    out: dict[str, Any] = {"message_chars": message_chars, "customer": customer, "session": session}
    if message is not None:
        out["manager_message"] = message
    return out


def parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def interval(event: Event) -> tuple[datetime, datetime]:
    end = parse_ts(event.ts)
    return end - timedelta(milliseconds=event.duration_ms or 0), end


def level_for(status: str, code: str | None) -> tuple[str | None, str | None]:
    if status == "error":
        # A fallback outcome (guardrail, response validation) has no code: a warning, not a failure.
        return ("ERROR", code) if code else ("WARNING", None)
    return None, None


def root_summary(bag: TurnBag, events: list[Event], payloads: bool) -> dict[str, Any]:
    start_ev = next((e for e in events if e.event == "run.start"), None)
    end_ev = next((e for e in reversed(events) if e.event == "run.end"), None)
    last = end_ev or (events[-1] if events else None)
    end = parse_ts(last.ts) if last is not None else datetime.min
    start = parse_ts(start_ev.ts) if start_ev is not None else (
        interval(end_ev)[0] if end_ev is not None else end
    )
    ref = start_ev or end_ev or (events[0] if events else None)
    customer = pseudonym(ref.customer_id) if ref is not None else None
    session = ref.session_id if ref is not None else None
    response = bag.response
    codes = [e.code for e in response.errors] if response is not None else []
    if end_ev is not None and end_ev.error_code:
        codes.append(end_ev.error_code)
    route = end_ev.data.get("route") if end_ev is not None else None
    sim_status = end_ev.data.get("simulation_status") if end_ev is not None else None
    if response is not None and response.simulation is not None:
        sim_status = response.simulation.status.value
    output = {
        "status": end_ev.status if end_ev is not None else "unknown",
        "readiness_status": response.readiness.status.value if response is not None else "ERROR",
        "route": route, "simulation_status": sim_status,
        "scenario_count": (
            len(response.simulation.scenarios) if response and response.simulation else 0
        ),
        "topic_codes": [t.code for t in response.investigation_topics] if response else [],
        "error_codes": codes,
    }
    version = next((e.context_version for e in reversed(events) if e.context_version), None)
    level, message = (
        level_for(end_ev.status, end_ev.error_code) if end_ev is not None else (None, None)
    )
    return {
        "start": start, "end": end, "session": session, "customer": customer, "output": output,
        "context_version": version, "level": level, "message": message,
        "input": root_input(
            message_chars=bag.message_chars, customer=customer, session=session,
            message=bag.manager_message if payloads else None,
        ),
    }
