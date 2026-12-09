import asyncio
import uuid

from app.observability import EventContext
from app.observability.trace_context import (
    current_trace_context,
    otel_trace_id,
    pseudonym,
    reset_trace_context,
    set_trace_context,
)


def test_pseudonym_is_stable_and_truncated() -> None:
    a = pseudonym("mgr-001")
    assert a == pseudonym("mgr-001") and a is not None
    assert len(a) == 16 and "mgr" not in a
    assert a != pseudonym("mgr-002")
    assert pseudonym(None) is None


def test_trace_id_mapping_is_stable_and_128_bit() -> None:
    u = uuid.uuid4()
    assert otel_trace_id(str(u)) == u.int
    free = otel_trace_id("tr-1")
    assert free == otel_trace_id("tr-1") and 0 < free < 2**128
    assert free != otel_trace_id("tr-2")


async def test_contextvar_is_isolated_per_task() -> None:
    assert current_trace_context() is None
    seen: dict[str, str | None] = {}

    async def run(name: str) -> None:
        token = set_trace_context(EventContext(trace_id=name))
        await asyncio.sleep(0)
        ctx = current_trace_context()
        seen[name] = ctx.trace_id if ctx else None
        reset_trace_context(token)

    await asyncio.gather(run("a"), run("b"))
    assert seen == {"a": "a", "b": "b"}
    assert current_trace_context() is None
