"""RF-16 privacy: both payload modes over every exported field (AC-5, AC-6)."""

from __future__ import annotations

import json
from typing import Any

from app.observability.turn_trace import TurnRecord, build_turn
from tests.observability.test_langfuse_trace_handoff import REQUEST, build
from tests.observability.trace_support import (
    bag_for,
    forbidden_keys_in,
    generation,
    turn_payloads,
)

MESSAGE = "MSG-SENTINEL quero pagar 1200"
PROMPT = 'SYS-SENTINEL <untrusted_document ref="doc-1">CHUNK-SENTINEL texto</untrusted_document>'
ANSWER = "ANSWER-SENTINEL"
CENTS = ("97500", "165000", "1980000", "2340000", "540000")  # the scenarios of the fixture


def dump(turn: TurnRecord) -> str:
    parts = [*turn_payloads(turn), [(s.name, s.value) for s in turn.scores]]
    return json.dumps(parts, default=str, ensure_ascii=False)


def noisy_bag(payloads: bool) -> Any:
    """A bag that also carries the notes and texts a payload-on run would hold."""
    bag = bag_for(payloads=payloads, message=MESSAGE)
    bag.manager_message = MESSAGE if payloads else None
    bag.notes = {
        "mcp.get_customer_context": [(
            {"customer_id": "cus-001", "manager_id": "mgr-001", "message": "NOTE-MESSAGE",
             "context_version": 2},
            {"customer": {"name": "NOTE-NAME", "income_cents": 1500000, "customer_id": "cus-001"},
             "content": "NOTE-CONTENT", "payload": "NOTE-PAYLOAD"},
        )],
        "rag.search": [("RAG-QUERY quero diminuir", {"chunks": [{"content": "CHUNK-SENTINEL"}]})],
    }
    gen = generation(text=True)
    bag.generations = [(gen.__class__(**{**gen.__dict__, "input_text": PROMPT,
                                         "output_text": ANSWER}), bag.generations[0][1])]
    if not payloads:  # the decorator drops the text itself when payloads are off
        bag.generations = [(generation(text=False), bag.generations[0][1])]
    return bag


def test_payloads_off_has_no_text_amounts_or_forbidden_keys() -> None:
    text = dump(build_turn(noisy_bag(False), False))
    for forbidden in (MESSAGE, "MSG-SENTINEL", "SYS-SENTINEL", "CHUNK-SENTINEL", ANSWER,
                      "NOTE-", "RAG-QUERY", "1500000", "manager_message", '"request":', '"response":'):
        assert forbidden not in text, forbidden
    for cents in CENTS:
        assert cents not in text, cents
    assert forbidden_keys_in(build_turn(noisy_bag(False), False)) == set()


def test_ids_are_pseudonymized() -> None:
    for payloads in (False, True):
        turn = build_turn(noisy_bag(payloads), payloads)
        text = dump(turn)
        assert "mgr-001" not in text and "cus-001" not in text
        assert turn.user_id and turn.metadata["customer"] and turn.input["customer"]
    on = build_turn(noisy_bag(True), True)
    call = next(o for o in on.observations if o.name == "mcp.call get_customer_context")
    assert call.input["request"]["customer_id"] == on.metadata["customer"]


def test_every_observation_has_a_summary() -> None:
    for payloads in (False, True):
        turn = build_turn(noisy_bag(payloads), payloads)
        assert turn.input and turn.output
        for obs in turn.observations:
            assert obs.input is not None and obs.output is not None, obs.name
            assert obs.metadata is not None


def test_payloads_on_adds_sanitized_text() -> None:
    turn = build_turn(noisy_bag(True), True)
    assert turn.input["manager_message"] == MESSAGE
    gen = next(o for o in turn.observations if o.type == "generation")
    assert gen.output == ANSWER and "SYS-SENTINEL" in gen.input
    call = next(o for o in turn.observations if o.name == "mcp.call get_customer_context")
    assert call.input["request"]["context_version"] == 2
    assert "message" not in call.input["request"]  # forbidden keys dropped
    assert call.output["response"]["customer"] == {
        "income_cents": 1500000, "customer_id": turn.metadata["customer"]
    }
    rag = next(o for o in turn.observations if o.name == "rag.search")
    assert rag.input["query"] == "RAG-QUERY quero diminuir"
    scenario = next(o for o in turn.observations if o.name == "scenario.cond-B")
    assert scenario.output["installment_cents"] == 97500
    assert forbidden_keys_in(turn) == set()
    text = dump(turn)
    for dropped in ("NOTE-MESSAGE", "NOTE-NAME", "NOTE-CONTENT", "NOTE-PAYLOAD"):
        assert dropped not in text


def test_chunk_text_never_sent() -> None:
    turn = build_turn(noisy_bag(True), True)
    assert "CHUNK-SENTINEL" not in dump(turn)
    gen = next(o for o in turn.observations if o.type == "generation")
    assert 'ref="doc-1"' in gen.input and "[text omitted]" in gen.input


async def test_no_key_or_secret_in_any_field() -> None:
    secrets = ("pk-SENTINEL-1", "sk-SENTINEL-2", "or-SENTINEL-3")
    env = {
        "LANGFUSE_PUBLIC_KEY": secrets[0], "LANGFUSE_SECRET_KEY": secrets[1],
        "OPENROUTER_API_KEY": secrets[2],
    }
    for payloads in (False, True):
        runner, sink, _ = build("READY", payloads=payloads, env=env)
        await runner.run("mgr-001", "t-priv", REQUEST)
        (turn,) = sink.turns
        text = dump(turn) + repr(turn)
        for secret in secrets:
            assert secret not in text
        assert "localhost:5432" not in text and "app_rw" not in text
        assert forbidden_keys_in(turn) == set()
        assert ("CHUNK-TEXT-SENTINEL" in text) is False
