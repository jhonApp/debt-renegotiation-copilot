"""Helpers shared by the eval tests: dataset subsets, scripted clients and a private temp folder."""

from __future__ import annotations

import dataclasses
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.llm import FakeLLMClient, LLMResponse
from evals.analyzer_run import recorded_llm_factory, run_analyzer_suite
from evals.budget import CostGuard
from evals.dataset import Dataset, load_dataset
from evals.models import AnalyzerSuiteResult


@contextmanager
def temp_dir() -> Iterator[Path]:
    """A private folder (the shared pytest temp root is not writable on every machine)."""
    with tempfile.TemporaryDirectory(prefix="eval-test-") as name:
        yield Path(name)


def subset(*case_ids: str) -> Dataset:
    dataset = load_dataset()
    chosen = [c for c in dataset.analyzer if c.id in case_ids]
    assert len(chosen) == len(case_ids)
    return dataclasses.replace(dataset, analyzer=chosen)


def priced(text: str, cost: float | None = 0.1) -> LLMResponse:
    return LLMResponse(
        text=text, input_tokens=50, output_tokens=20, model="priced-model", cost_usd=cost
    )


def priced_client(text: str, cost: float | None = 0.1) -> FakeLLMClient:
    return FakeLLMClient(priced(text, cost), model="priced-model")


async def fake_suite(dataset: Dataset | None = None, k: int = 3) -> AnalyzerSuiteResult:
    data = dataset if dataset is not None else load_dataset()
    return await run_analyzer_suite(
        data, recorded_llm_factory(data), k, CostGuard(enforce=False)
    )
