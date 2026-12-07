"""Document parsing and chunking (ADR-004): paragraphs grouped up to a size, no overlap."""

from __future__ import annotations

import re
from pathlib import PurePath

from pydantic import ValidationError

from app.rag.models import KnowledgeDocument

MAX_CHUNK_CHARS = 1200  # about 300 tokens for Portuguese text
_FRONT_MATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)
_REQUIRED = ("doc_id", "doc_type", "customer_id", "title")


class DocumentError(Exception):
    """Invalid corpus document. Names the file and the field, never the content."""


def parse_document(text: str, filename: str) -> KnowledgeDocument:
    name = PurePath(filename).name
    match = _FRONT_MATTER.match(text)
    if not match:
        raise DocumentError(f"{name}: front matter is missing")
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip()
    for field in _REQUIRED:
        if not meta.get(field):
            raise DocumentError(f"{name}: front matter field {field} is missing")
    customer = None if meta["customer_id"].lower() == "null" else meta["customer_id"]
    try:
        return KnowledgeDocument(
            doc_id=meta["doc_id"],
            doc_type=meta["doc_type"],
            customer_id=customer,
            title=meta["title"],
            body=text[match.end():].strip(),
        )
    except ValidationError as exc:
        fields = sorted({str(e["loc"][0]) for e in exc.errors() if e["loc"]})
        raise DocumentError(f"{name}: invalid front matter field {', '.join(fields)}") from exc


def chunk_document(doc: KnowledgeDocument, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split the body on blank lines and group consecutive paragraphs up to `max_chars`.

    A paragraph above the limit stays whole (no mid-sentence cut). The title is prepended to the
    first chunk. Never returns an empty chunk.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", doc.body) if p.strip()]
    groups: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + 2 + len(paragraph) > max_chars:
            groups.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    if current:
        groups.append(current)
    if not groups:
        return []
    groups[0] = f"{doc.title}\n\n{groups[0]}"
    return groups
