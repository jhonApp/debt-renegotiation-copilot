"""Dataset loader: JSONL files plus a manifest, validated before any model call (spec Section 1).

Every failure raises `DatasetError` naming the file and the line, never the message content.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.rag.chunking import parse_document
from evals.models import REQUIRED_TAGS, AnalyzerCase, Manifest, RagCase

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = REPO_ROOT / "evals"
DEFAULT_DOCS_DIR = REPO_ROOT / "db" / "seed" / "docs"
MIN_ANALYZER_CASES, MAX_ANALYZER_CASES = 20, 30
MIN_HELDOUT_SHARE = 0.2


class DatasetError(Exception):
    """Invalid dataset. The message names the file and the line, never the content."""


@dataclass(frozen=True)
class Dataset:
    manifest: Manifest
    analyzer: list[AnalyzerCase]
    rag: list[RagCase]
    recorded: dict[str, list[str]] = field(default_factory=dict)
    docs: dict[str, tuple[str, str | None, str]] = field(default_factory=dict)
    # doc_id -> (doc_type, customer_id, chunk text) of the seed corpus


def heldout_hash(analyzer: list[AnalyzerCase], rag: list[RagCase]) -> str:
    """SHA-256 over the ids and contents of every held-out case, in a stable order."""
    items: list[dict[str, Any]] = [
        {"suite": "analyzer", **c.model_dump(mode="json")} for c in analyzer if c.split == "heldout"
    ] + [{"suite": "rag", **c.model_dump(mode="json")} for c in rag if c.split == "heldout"]
    items.sort(key=lambda i: (i["suite"], i["id"]))
    blob = json.dumps(items, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _read_lines[T: BaseModel](path: Path, model: type[T]) -> list[T]:
    if not path.is_file():
        raise DatasetError(f"{path.name}: file not found")
    out: list[T] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            out.append(model.model_validate_json(line))
        except ValidationError as exc:
            fields = sorted({".".join(str(p) for p in e["loc"]) for e in exc.errors()})
            raise DatasetError(f"{path.name} line {number}: invalid ({', '.join(fields)})") from exc
    return out


def load_seed_docs(docs_dir: Path) -> dict[str, tuple[str, str | None, str]]:
    """doc_id -> (doc_type, customer_id, text the worker would see) of the seed corpus."""
    from app.rag.chunking import chunk_document

    docs: dict[str, tuple[str, str | None, str]] = {}
    for path in sorted(docs_dir.glob("*.md")):
        doc = parse_document(path.read_text(encoding="utf-8"), path.name)
        docs[doc.doc_id] = (doc.doc_type, doc.customer_id, "\n\n".join(chunk_document(doc)))
    if not docs:
        raise DatasetError("seed corpus not found")
    return docs


def _check_unique(ids: list[str], name: str) -> None:
    seen: set[str] = set()
    for item in ids:
        if item in seen:
            raise DatasetError(f"{name}: duplicate id {item}")
        seen.add(item)


def load_dataset(root: Path = DEFAULT_ROOT, docs_dir: Path = DEFAULT_DOCS_DIR) -> Dataset:
    base = root / "dataset"
    try:
        manifest = Manifest.model_validate_json((base / "manifest.json").read_text("utf-8"))
    except (OSError, ValidationError) as exc:
        raise DatasetError("manifest.json: missing or invalid") from exc
    analyzer = _read_lines(base / "analyzer.jsonl", AnalyzerCase)
    rag = _read_lines(base / "rag.jsonl", RagCase)
    _check_unique([c.id for c in analyzer], "analyzer.jsonl")
    _check_unique([c.id for c in rag], "rag.jsonl")
    docs = load_seed_docs(docs_dir)

    for a in analyzer:
        unknown = sorted((set(a.doc_ids) | set(a.expected.removed_doc_ids)) - set(docs))
        if unknown:
            raise DatasetError(f"analyzer.jsonl case {a.id}: unknown doc_ids {', '.join(unknown)}")
    for r in rag:
        unknown = sorted(set(r.relevant) - set(docs))
        if unknown:
            raise DatasetError(f"rag.jsonl case {r.id}: unknown doc_ids {', '.join(unknown)}")

    if not MIN_ANALYZER_CASES <= len(analyzer) <= MAX_ANALYZER_CASES:
        raise DatasetError(f"analyzer.jsonl: {len(analyzer)} cases, expected 20 to 30")
    heldout = sum(1 for c in analyzer if c.split == "heldout")
    if heldout < MIN_HELDOUT_SHARE * len(analyzer):
        raise DatasetError("analyzer.jsonl: held-out is below 20% of the cases")
    covered = {t for c in analyzer for t in c.tags}
    missing = sorted(REQUIRED_TAGS - covered)
    if missing:
        raise DatasetError(f"analyzer.jsonl: hard cases not covered: {', '.join(missing)}")

    counts = (len(analyzer), len(rag), heldout, sum(1 for c in rag if c.split == "heldout"))
    declared = (
        manifest.analyzer_cases, manifest.rag_cases, manifest.heldout_analyzer,
        manifest.heldout_rag,
    )
    if counts != declared:
        raise DatasetError("manifest.json: counts do not match the dataset files")
    if heldout_hash(analyzer, rag) != manifest.heldout_sha256:
        raise DatasetError(
            "manifest.json: held-out cases changed; edit them only with a dataset_version bump "
            "and a new heldout_sha256"
        )
    recorded = load_recorded(base / "recorded" / "analyzer.json")
    return Dataset(manifest, analyzer, rag, recorded, docs)


def load_recorded(path: Path) -> dict[str, list[str]]:
    """case_id -> recorded model texts (fake mode). An absent file is an empty mapping."""
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DatasetError(f"{path.name}: invalid JSON") from exc
    if not isinstance(raw, dict) or not all(
        isinstance(v, list) and v and all(isinstance(t, str) for t in v) for v in raw.values()
    ):
        raise DatasetError(f"{path.name}: expected a mapping of case id to a list of texts")
    return {str(k): list(v) for k, v in raw.items()}
