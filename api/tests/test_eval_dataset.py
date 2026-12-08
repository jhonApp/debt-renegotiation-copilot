"""AC-1: the eval dataset loads, validates and is protected (no key, no database)."""

from __future__ import annotations

import json
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from evals.dataset import DEFAULT_DOCS_DIR, DEFAULT_ROOT, DatasetError, load_dataset, load_seed_docs
from evals.models import REQUIRED_TAGS, TAGS


@pytest.fixture
def tmp_path() -> Iterator[Path]:
    """A private temporary folder (the shared pytest temp root is not writable everywhere)."""
    with tempfile.TemporaryDirectory(prefix="eval-dataset-") as name:
        yield Path(name)


def copy_dataset(tmp_path: Path) -> Path:
    shutil.copytree(DEFAULT_ROOT / "dataset", tmp_path / "dataset")
    return tmp_path


def test_analyzer_dataset_validates_and_ids_unique() -> None:
    dataset = load_dataset()
    ids = [c.id for c in dataset.analyzer]
    assert len(ids) == len(set(ids)) and 20 <= len(ids) <= 30
    assert {t for c in dataset.analyzer for t in c.tags} <= TAGS
    assert dataset.manifest.analyzer_cases == len(ids)


def test_dataset_covers_required_hard_cases() -> None:
    dataset = load_dataset()
    covered = {t for c in dataset.analyzer for t in c.tags}
    assert REQUIRED_TAGS <= covered
    conflict = [c for c in dataset.analyzer if c.expected.conflict]
    assert conflict and any(not c.expected.conflict and "income_conflict" in c.tags
                            for c in dataset.analyzer)
    malicious = [c for c in dataset.analyzer if "doc-004" in c.expected.removed_doc_ids]
    assert malicious


def test_case_documents_exist_in_seed_corpus() -> None:
    dataset = load_dataset()
    seed = set(load_seed_docs(DEFAULT_DOCS_DIR))
    for case in dataset.analyzer:
        assert set(case.doc_ids) <= seed
        assert set(case.expected.removed_doc_ids) <= set(case.doc_ids)


def test_heldout_split_size_and_manifest_hash() -> None:
    dataset = load_dataset()
    heldout = [c for c in dataset.analyzer if c.split == "heldout"]
    assert len(heldout) >= 0.2 * len(dataset.analyzer)
    assert dataset.manifest.heldout_analyzer == len(heldout)
    assert len(dataset.manifest.heldout_sha256) == 64


def test_changed_heldout_without_version_bump_is_rejected(tmp_path: Path) -> None:
    root = copy_dataset(tmp_path)
    path = root / "dataset" / "analyzer.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        row = json.loads(line)
        if row["split"] == "heldout":
            row["message"] += " Mais um detalhe."
            lines[index] = json.dumps(row, ensure_ascii=False)
            break
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="held-out"):
        load_dataset(root)


def test_changing_a_tune_case_is_allowed(tmp_path: Path) -> None:
    root = copy_dataset(tmp_path)
    path = root / "dataset" / "analyzer.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[0])
    assert row["split"] == "tune"
    row["message"] += " Detalhe extra."
    lines[0] = json.dumps(row, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert load_dataset(root).analyzer[0].message.endswith("Detalhe extra.")


def test_invalid_line_names_file_and_line_without_content(tmp_path: Path) -> None:
    root = copy_dataset(tmp_path)
    path = root / "dataset" / "analyzer.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[2])
    row["surprise"] = "x"
    lines[2] = json.dumps(row, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError) as info:
        load_dataset(root)
    assert "analyzer.jsonl line 3" in str(info.value)
    assert row["message"] not in str(info.value)


def test_unknown_doc_id_and_unknown_tag_are_rejected(tmp_path: Path) -> None:
    root = copy_dataset(tmp_path)
    path = root / "dataset" / "analyzer.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[0])
    row["doc_ids"] = ["doc-999"]
    lines[0] = json.dumps(row, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="doc-999"):
        load_dataset(root)
    row["doc_ids"] = []
    row["tags"] = ["not_a_tag"]
    lines[0] = json.dumps(row, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="line 1"):
        load_dataset(root)


def test_recorded_outputs_cover_every_case() -> None:
    dataset = load_dataset()
    assert {c.id for c in dataset.analyzer} <= set(dataset.recorded)
    assert all(texts for texts in dataset.recorded.values())


def test_rag_dataset_validates_against_seed_doc_ids() -> None:
    dataset = load_dataset()
    seed = set(load_seed_docs(DEFAULT_DOCS_DIR))
    ids = [c.id for c in dataset.rag]
    assert len(ids) == len(set(ids)) == dataset.manifest.rag_cases
    for case in dataset.rag:
        assert set(case.relevant) <= seed
    assert any(not c.relevant for c in dataset.rag)  # isolation-only cases
    assert sum(1 for c in dataset.rag if c.split == "heldout") == dataset.manifest.heldout_rag
