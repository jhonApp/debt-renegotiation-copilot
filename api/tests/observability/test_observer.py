import io
import json
from datetime import UTC, datetime

from app.observability import (
    CompositeObserver,
    EventContext,
    InMemoryRunStore,
    JsonLinesObserver,
    make_event,
    timed_step,
)

CTX = EventContext(
    trace_id="tr-1",
    session_id="s-1",
    context_version=2,
    manager_id="mgr-001",
    customer_id="cus-001",
)
COMMON = {
    "ts", "trace_id", "session_id", "context_version", "manager_id", "customer_id", "component",
    "event", "step", "status", "duration_ms", "error_code",
}


def test_run_events_share_trace_id_and_common_fields() -> None:
    out = io.StringIO()
    store = InMemoryRunStore()
    obs = CompositeObserver(JsonLinesObserver(out), store)
    obs.emit(make_event(CTX, "run.start", "run"))
    with timed_step(obs, CTX, "session.load", "load_session"):
        pass
    obs.emit(make_event(CTX, "run.end", "run", readiness_status="READY"))
    lines = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [e["event"] for e in lines] == ["run.start", "session.load", "run.end"]
    for e in lines:
        assert COMMON <= set(e)
        assert e["trace_id"] == "tr-1" and e["session_id"] == "s-1" and e["component"] == "python"
        assert e["manager_id"] == "mgr-001" and e["customer_id"] == "cus-001"
    assert lines[1]["duration_ms"] is not None
    run = store.get_run("tr-1")
    assert run is not None and len(run) == 3


def test_jsonl_lines_are_valid_json() -> None:
    out = io.StringIO()
    obs = JsonLinesObserver(out)
    now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    obs.emit(make_event(CTX, "mcp.call", "mcp", duration_ms=12, now=now, tool="t", retries=1))
    obs.emit(make_event(CTX, "mcp.call", "mcp", "error", error_code="MCP_TIMEOUT", now=now))
    lines = out.getvalue().splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["ts"] == "2026-12-07T12:00:00Z"
    assert first["data"] == {"tool": "t", "retries": 1}
    assert json.loads(lines[1])["error_code"] == "MCP_TIMEOUT"


def test_forbidden_content_keys_are_dropped() -> None:
    out = io.StringIO()
    obs = JsonLinesObserver(out)
    event = make_event(
        CTX, "llm.call", "llm", message="secret text", prompt="p", raw_output="r",
        document_text="d", content="c", payload={"x": 1}, name="Ana",
        safe=1, nested={"message": "m", "ok": True},
    )
    obs.emit(event)
    text = out.getvalue()
    for leaked in ("secret text", '"prompt"', '"raw_output"', '"document_text"', '"Ana"', '"m"'):
        assert leaked not in text
    line = json.loads(text)
    assert line["data"] == {"safe": 1, "nested": {"ok": True}}
    assert line["dropped_keys"] == 8
    assert event.dropped_keys == 8


def test_a_broken_sink_never_breaks_the_run() -> None:
    class Broken:
        def write(self, _: str) -> int:
            raise OSError("closed")

        def flush(self) -> None:
            raise OSError("closed")

    store = InMemoryRunStore()
    CompositeObserver(JsonLinesObserver(Broken()), store).emit(make_event(CTX, "run.start", "run"))  # type: ignore[arg-type]
    assert len(store) == 1


def test_timed_step_records_error_code_and_reraises() -> None:
    import pytest

    from app.errors import AppError, ErrorCode

    store = InMemoryRunStore()
    with pytest.raises(AppError), timed_step(store, CTX, "session.load", "load_session"):
        raise AppError(ErrorCode.SESSION_CONFLICT, "x")
    event = store.get_run("tr-1")[0]  # type: ignore[index]
    assert event.status == "error" and event.error_code == "SESSION_CONFLICT"
