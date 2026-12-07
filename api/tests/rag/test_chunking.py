import pytest

from app.rag import MAX_CHUNK_CHARS, DocumentError, chunk_document, parse_document

DOC = """---
doc_id: doc-001
doc_type: attendance_history
customer_id: cus-001
title: Primeiro contato
---

# Primeiro contato

Cliente procurou a agencia.

Combinado novo contato.
"""


def test_front_matter_is_parsed() -> None:
    doc = parse_document(DOC, "db/seed/docs/doc-001.md")
    assert (doc.doc_id, doc.doc_type, doc.customer_id, doc.title) == (
        "doc-001", "attendance_history", "cus-001", "Primeiro contato",
    )
    assert doc.body.startswith("# Primeiro contato") and "---" not in doc.body
    institutional = parse_document(
        DOC.replace("customer_id: cus-001", "customer_id: null").replace(
            "attendance_history", "policy"
        ),
        "x.md",
    )
    assert institutional.customer_id is None and institutional.doc_type == "policy"


def test_paragraphs_are_grouped_up_to_the_limit() -> None:
    doc = parse_document(DOC, "x.md")
    assert len(chunk_document(doc)) == 1  # all paragraphs fit in one chunk
    paragraph = "a" * 500
    long_doc = parse_document(
        DOC.split("# Primeiro")[0] + "\n\n".join([paragraph] * 5), "x.md"
    )
    chunks = chunk_document(long_doc, max_chars=1100)
    assert len(chunks) == 3  # 2 + 2 + 1 paragraphs
    for chunk in chunks:
        body = chunk.removeprefix("Primeiro contato\n\n")
        assert len(body) <= 1100
    assert sum(c.count(paragraph) for c in chunks) == 5  # nothing lost, nothing duplicated


def test_oversized_paragraph_is_its_own_chunk() -> None:
    big = "palavra " * 400  # 3200 characters, above the limit
    doc = parse_document(DOC.split("# Primeiro")[0] + f"curto\n\n{big.strip()}\n\nfim", "x.md")
    chunks = chunk_document(doc)
    assert len(chunks) == 3
    assert chunks[1] == big.strip()  # kept whole, no mid-sentence cut
    assert len(chunks[1]) > MAX_CHUNK_CHARS


def test_title_is_prepended_to_first_chunk() -> None:
    doc = parse_document(DOC, "x.md")
    chunks = chunk_document(doc, max_chars=40)
    assert chunks[0].startswith("Primeiro contato\n\n")
    assert all(not c.startswith("Primeiro contato\n\n") for c in chunks[1:])
    assert all(c.strip() for c in chunks)
    empty_body = parse_document(DOC.split("# Primeiro")[0], "x.md")
    assert chunk_document(empty_body) == []


@pytest.mark.parametrize(
    ("text", "needle"),
    [
        ("no front matter at all", "front matter is missing"),
        (DOC.replace("doc_id: doc-001\n", ""), "doc_id"),
        (DOC.replace("title: Primeiro contato\n", ""), "title"),
        (DOC.replace("attendance_history", "gossip"), "doc_type"),
        (DOC.replace("customer_id: cus-001", "customer_id: cus 001"), "customer_id"),
        (DOC.replace("doc-001", "doc 001"), "doc_id"),
    ],
)
def test_invalid_front_matter_raises_document_error(text: str, needle: str) -> None:
    with pytest.raises(DocumentError) as info:
        parse_document(text, "db/seed/docs/doc-bad.md")
    message = str(info.value)
    assert "doc-bad.md" in message and needle in message
    assert "Cliente procurou" not in message  # never the content
