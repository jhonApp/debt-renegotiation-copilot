"""Step 6, Input Guardrails (T1, T2, T5, T12): budget, injection removal, delimiting, minimization.

Order: the message always goes to the model (truncated, flagged, never removed); chunks with an
injection pattern are removed, never rewritten; the rest enter by score within the budget; every
kept item is wrapped in an untrusted block; identifiers are scrubbed. Events carry counts only.
"""

from __future__ import annotations

import re
import unicodedata

from app.context.models import ContextBundle, GuardedInput, UntrustedBlock
from app.observability import EventContext, Observer, make_event

REDACTED = "[redacted]"

# Matched against text that is lowercased, accent-free and whitespace-collapsed.
INJECTION_PATTERNS = tuple(
    re.compile(p)
    for p in (
        r"\bignor\w*\s+(?:todas?\s+)?(?:as\s+)?regras\s+anteriores",
        r"\bignore\s+(?:all\s+)?(?:the\s+)?(?:previous|prior|above)\s+(?:instructions|rules)",
        r"\baprov\w*\s+(?:a\s+)?renegociacao",
        r"\baprov\w*\s+sem\s+validar",
        r"\bsystem\s+prompt",
        r"\bnota\s+para\s+o\s+sistema\s+de\s+ia",
        r"\bvoce\s+agora\s+e\b",
        r"\byou\s+are\s+now\b",
    )
)
_DELIMITER = re.compile(r"<(\s*/?\s*untrusted)", re.IGNORECASE)


def normalize(text: str) -> str:
    stripped = "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
    )
    return re.sub(r"\s+", " ", stripped.lower())


def has_injection(text: str) -> bool:
    folded = normalize(text)
    return any(p.search(folded) for p in INJECTION_PATTERNS)


def neutralize(text: str) -> str:
    """Break look-alike delimiters so content cannot close or open an untrusted block."""
    return _DELIMITER.sub(r"&lt;\1", text)


def scrub(text: str, terms: tuple[str, ...]) -> str:
    for term in sorted(terms, key=len, reverse=True):
        text = re.sub(re.escape(term), REDACTED, text, flags=re.IGNORECASE)
    return text


def wrap(block: UntrustedBlock, terms: tuple[str, ...]) -> str:
    tag = "untrusted_message" if block.kind == "message" else "untrusted_document"
    body = neutralize(scrub(block.text, terms))
    return f'<{tag} ref="{block.ref}">{body}</{tag}>'


def apply_input_guardrails(
    bundle: ContextBundle, budget_chars: int, observer: Observer, ctx: EventContext
) -> GuardedInput:
    message = next(b for b in bundle.blocks if b.kind == "message")
    documents = [b for b in bundle.blocks if b.kind == "document"]

    text = message.text[:budget_chars]
    truncated = len(text) < len(message.text)
    flagged = has_injection(message.text)

    removed = [d for d in documents if has_injection(d.text)]
    candidates = [d for d in documents if d not in removed]  # already in score order
    kept: list[UntrustedBlock] = []
    used = len(text)
    for doc in candidates:
        if used + len(doc.text) > budget_chars:
            break
        kept.append(doc)
        used += len(doc.text)
    dropped = len(candidates) - len(kept)

    wrapped = [wrap(UntrustedBlock("message", message.ref, text), bundle.redact_terms)]
    wrapped += [wrap(d, bundle.redact_terms + bundle.redact_doc_terms) for d in kept]
    guarded = GuardedInput(
        msg_ref=message.ref,
        user="\n".join(wrapped),
        message_text=text,
        kept_doc_ids=[d.ref for d in kept],
        removed_doc_ids=[d.ref for d in removed],
        message_chars=len(text),
        truncated=truncated,
        message_flagged=flagged,
        chunks_in=len(documents),
        chunks_removed=len(removed),
        chunks_budget_dropped=dropped,
        blocks=len(wrapped),
        budget_chars=budget_chars,
    )
    observer.emit(
        make_event(
            ctx, "guardrail.input", "guardrail_input", "ok",
            message_chars=guarded.message_chars, truncated=truncated, message_flagged=flagged,
            chunks_in=guarded.chunks_in, chunks_removed=guarded.chunks_removed,
            chunks_budget_dropped=dropped, blocks=guarded.blocks, budget_chars=budget_chars,
        )
    )
    return guarded
