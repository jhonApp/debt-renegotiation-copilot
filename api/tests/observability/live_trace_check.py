"""RF-16 live check (AC-12) as a plain module, so it also runs in the api container (no pytest).

Replays the recorded turn through the real `LangfuseTraceSink`, then reads the trace back from
Langfuse and checks its shape. No model is called (cost US$ 0). It needs LIVE_APPROVED=1 and
LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_HOST in the process environment, never reads
an env file and never prints a key. From the repository root of an environment with the extra:
LIVE_APPROVED=1 python -m tests.observability.live_trace_check
"""

from __future__ import annotations

import os
import sys
import time
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from app.config import load_settings
from app.observability import otel_trace_id
from app.observability.events import FORBIDDEN_KEYS
from app.observability.langfuse_trace import LangfuseTraceObserver, LangfuseTraceSink
from tests.observability.trace_replay import replay_fixture

NEEDED = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST")
EXPECTED_PARENTS: dict[str, str | None] = {  # None: child of the root `manager_turn`
    "node.context_intelligence": None,
    "session.load": "node.context_intelligence",
    "mcp.call get_customer_context": "node.context_intelligence",
    "rag.search": "node.context_intelligence",
    "analyzer": "node.context_intelligence",
    "llm.complete": "analyzer",
    "guardrail.output": "node.context_intelligence",
    "session.save": "node.context_intelligence",
    "node.decision": None,
    "readiness": "node.decision",
    "mcp.call validate_decision_readiness": "readiness",
    "rule.R1": "readiness",
    "simulation": "node.decision",
    "mcp.call simulate_renegotiation": "simulation",
    "scenario.cond-A": "simulation",
    "persist.decision": "node.decision",
}
SCORES = {"readiness_status", "tool_success", "analysis_accepted"}


def approved(env: Mapping[str, str]) -> bool:
    return env.get("LIVE_APPROVED") == "1" and all(env.get(name) for name in NEEDED)


def _keys(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys(v)}
    return set()


def run_live_check(env: Mapping[str, str]) -> dict[str, Any]:
    """Send and read back one trace. Raises AssertionError on a wrong shape; returns the evidence."""
    from langfuse import Langfuse

    settings = load_settings({
        "DATABASE_URL": "postgresql://u:p@localhost:5432/d", "LANGFUSE_ENABLED": "true",
        **{name: env[name] for name in NEEDED},
    })
    app_trace = f"tr-live-rf16-{uuid.uuid4().hex[:12]}"
    session = str(uuid.uuid4())
    trace_id = f"{otel_trace_id(app_trace):032x}"
    since = datetime.now(UTC) - timedelta(minutes=1)

    sink = LangfuseTraceSink.from_settings(settings)
    replay_fixture(
        LangfuseTraceObserver(sink, include_payloads=False), trace_id=app_trace, session_id=session
    )
    sink.flush(15.0)  # bounded, like the shutdown flush

    client = Langfuse(
        public_key=settings.langfuse_public_key, secret_key=settings.langfuse_secret_key,
        base_url=settings.langfuse_host,
    )
    rows: list[Any] = []
    for _ in range(12):  # ingestion is asynchronous: poll for about a minute
        rows = [
            obs
            for page in client.iter_observation_pages(
                trace_id=trace_id, from_start_time=since, limit=100,
                fields="core,basic,io,metadata,model,usage",
            )
            for obs in page.data
        ]
        if len(rows) > len(EXPECTED_PARENTS):
            break
        time.sleep(5)
    by_id = {o.id: o for o in rows}
    names = {o.name: o for o in rows}
    assert "manager_turn" in names, f"root not delivered; got {sorted(names)}"
    root = names["manager_turn"]
    for name, parent in EXPECTED_PARENTS.items():
        assert name in names, f"missing observation {name}"
        expected = root.id if parent is None else names[parent].id
        assert names[name].parent_observation_id == expected, f"{name}: wrong parent"
    assert names["llm.complete"].type == "GENERATION"
    assert names["mcp.call get_customer_context"].type == "TOOL"
    assert {o.session_id for o in rows} == {session}
    assert all(o.user_id and o.user_id != "mgr-001" for o in rows)
    for obs in rows:
        assert not (_keys(obs.input) | _keys(obs.output)) & FORBIDDEN_KEYS, obs.name
    assert "SYSTEM PROMPT TEXT" not in str(names["llm.complete"].input or "")  # payloads off

    scores: list[Any] = []
    for _ in range(6):
        scores = list(client.api.scores.get_many(trace_id=trace_id, limit=50).data)
        if SCORES <= {s.name for s in scores}:
            break
        time.sleep(5)
    assert SCORES <= {s.name for s in scores}, f"scores delivered: {sorted(s.name for s in scores)}"
    return {
        "trace_id": trace_id, "session_id": session, "observations": {
            o.name: by_id[o.parent_observation_id].name if o.parent_observation_id in by_id else None
            for o in rows
        },
        "scores": sorted(s.name for s in scores),
        "url": client.get_trace_url(trace_id=trace_id),
    }


def main() -> int:
    if not approved(os.environ):
        print(f"live check: needs LIVE_APPROVED=1 and {', '.join(NEEDED)} in the environment")
        return 2
    evidence = run_live_check(os.environ)
    print(evidence)  # ids, names, parents and scores; never a key or text
    return 0


if __name__ == "__main__":
    sys.exit(main())
