"""CLI of the eval harness: `python -m evals` (spec Section 5). Exit codes: 0, 2, 3.

Real mode needs OPENROUTER_API_KEY, LLM_MODEL and LIVE_APPROVED=1 in the process environment.
The env file is read only for the database and the embedding model of the RAG suite.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, TextIO

from app.errors import ConfigError
from app.llm import LLMClient, OpenRouterClient
from evals.analyzer_run import (
    LlmFactory,
    MissingRecordedOutput,
    check_recorded,
    recorded_llm_factory,
    run_analyzer_suite,
)
from evals.budget import MAX_COST_CAP_USD, CostGuard
from evals.dataset import DEFAULT_ROOT, REPO_ROOT, Dataset, DatasetError, load_dataset
from evals.langfuse_sync import (
    DatasetSink,
    LangfuseDatasetSink,
    preflight,
    sync_enabled,
    sync_to_langfuse,
)
from evals.models import AnalyzerSuiteResult, RagSuiteResult, SplitFilter
from evals.rag_run import run_rag_suite_from_env
from evals.report import ReportError, build_report, check_baseline, metric_lines, write_report

EXIT_OK, EXIT_USAGE, EXIT_ABORTED = 0, 2, 3
ENV_FILE_KEYS = ("DATABASE_URL", "EMBEDDING_MODEL", "EMBEDDING_CACHE_DIR")
REAL_REQUIREMENTS = ("OPENROUTER_API_KEY", "LLM_MODEL")


class UsageError(Exception):
    """A usage or data error: exit 2, the message names a variable or a file, never a value."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m evals", description="Run the evals")
    parser.add_argument("--suite", choices=["analyzer", "rag", "all"], default="all")
    parser.add_argument("--llm", choices=["fake", "real"], default="fake")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--split", choices=["tune", "heldout", "all"], default="all")
    parser.add_argument("--cost-cap", type=float, default=MAX_COST_CAP_USD)
    parser.add_argument("--env-file", type=Path, default=REPO_ROOT / ".env.local")
    parser.add_argument("--out", type=Path, default=DEFAULT_ROOT / "reports")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--force", action="store_true")
    return parser


def read_env_file(path: Path) -> dict[str, str]:
    """Only the non-secret integration settings of the RAG suite are read from the file."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key in ENV_FILE_KEYS:
            values[key] = value
    return values


def git_commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True,
            text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return done.stdout.strip() or "unknown"


def validate(args: argparse.Namespace, env: Mapping[str, str]) -> None:
    if not 1 <= args.k <= 10:
        raise UsageError("--k must be between 1 and 10")
    if not 0 < args.cost_cap <= MAX_COST_CAP_USD:
        raise UsageError(f"--cost-cap must be greater than 0 and at most {MAX_COST_CAP_USD}")
    if args.baseline and args.llm != "real":
        raise UsageError("--baseline needs --llm real")
    if args.llm == "real":
        missing = [n for n in REAL_REQUIREMENTS if not env.get(n, "").strip()]
        if env.get("LIVE_APPROVED") != "1":
            missing.append("LIVE_APPROVED=1")
        if missing:
            raise UsageError(
                "real mode needs these in the process environment: " + ", ".join(missing)
            )


def real_client(env: Mapping[str, str]) -> LLMClient:
    return OpenRouterClient(
        env["OPENROUTER_API_KEY"], env["LLM_MODEL"],
        base_url=env.get("LLM_BASE_URL", "").strip() or "https://openrouter.ai/api/v1",
        timeout_s=60.0, max_retries=1,
    )


async def run_suites(
    args: argparse.Namespace, env: Mapping[str, str], client: LLMClient | None
) -> tuple[AnalyzerSuiteResult | None, RagSuiteResult | None, str, str, str, Dataset]:
    dataset = load_dataset()
    split: SplitFilter = args.split
    analyzer: AnalyzerSuiteResult | None = None
    rag: RagSuiteResult | None = None
    provider, model = "fake", "recorded"
    if args.suite in ("analyzer", "all"):
        guard = CostGuard(args.cost_cap, enforce=args.llm == "real")
        factory: LlmFactory
        if args.llm == "real":
            live = client if client is not None else real_client(env)
            provider, model = live.provider, live.model
            factory = lambda case, repeat: live  # noqa: E731
        else:
            check_recorded(dataset, [c for c in dataset.analyzer
                                     if split == "all" or c.split == split])
            factory = recorded_llm_factory(dataset)
        analyzer = await run_analyzer_suite(dataset, factory, args.k, guard, split)
    if args.suite in ("rag", "all"):
        merged = {**read_env_file(args.env_file),
                  **{k: env[k] for k in ENV_FILE_KEYS if env.get(k)}}
        rag = await run_rag_suite_from_env(dataset, merged, split)
    return analyzer, rag, provider, model, dataset.manifest.dataset_version, dataset


def print_sync(
    dataset: Dataset, report: dict[str, Any], env: Mapping[str, str],
    sink_factory: Callable[[Mapping[str, str]], DatasetSink] | None, stream: TextIO,
) -> None:
    """Last step (RF-14): never raises and never changes the exit code (ADR-018)."""
    try:
        sink = (sink_factory or LangfuseDatasetSink.from_env)(env)
    except Exception as exc:  # noqa: BLE001
        print(f"langfuse.sync_error {type(exc).__name__}", file=sys.stderr)
        return
    summary = sync_to_langfuse(dataset, report, sink)
    # Counts only: the host is never printed, a URL can carry credentials (CodeQL
    # py/clear-text-logging-sensitive-data).
    print(f"langfuse: synced {summary.items} items, {summary.runs} runs", file=stream)


def main(
    argv: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
    client: LLMClient | None = None,
    out: TextIO | None = None,
    sink_factory: Callable[[Mapping[str, str]], DatasetSink] | None = None,
) -> int:
    stream = out if out is not None else sys.stdout
    source = os.environ if env is None else env
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:  # argparse already printed the usage error
        return int(exc.code) if isinstance(exc.code, int) else EXIT_USAGE
    try:
        validate(args, source)
        syncing = sync_enabled(source)
        if syncing:  # fail before spending anything (RF-14)
            preflight(source)
        if args.baseline:  # fail before spending anything
            check_baseline({"llm_mode": "real", "status": "ok"}, args.out, args.force)
        factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
        analyzer, rag, provider, model, version, dataset = asyncio.run(
            run_suites(args, source, client), loop_factory=factory
        )
    except (UsageError, ReportError, DatasetError, MissingRecordedOutput, ConfigError) as exc:
        detail = f"missing recorded output for case {exc}" if isinstance(
            exc, MissingRecordedOutput) else str(exc)
        print(f"evals: {detail}", file=sys.stderr)
        return EXIT_USAGE
    report = build_report(
        llm_mode=args.llm, provider=provider, model=model, k=args.k, cost_cap_usd=args.cost_cap,
        dataset_version=version, commit=git_commit(), analyzer=analyzer, rag=rag,
        split=args.split,
    )
    try:
        paths = write_report(report, args.out, baseline=args.baseline, force=args.force)
    except ReportError as exc:
        print(f"evals: {exc}", file=sys.stderr)
        return EXIT_USAGE
    print(f"llm: {args.llm}  model: {model}  k: {args.k}  cost: {report['cost_usd']}"
          f" of cap {args.cost_cap}", file=stream)
    for line in metric_lines(report):
        print(line, file=stream)
    for path in paths:
        print(f"report: {path}", file=stream)
    if syncing:
        print_sync(dataset, report, source, sink_factory, stream)
    return EXIT_ABORTED if report["status"] == "aborted_cost_cap" else EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
