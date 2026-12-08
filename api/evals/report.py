"""Report writer: JSON and Markdown with the same content (spec Section 5).

The report holds case ids, split, rates and grader names. It never holds a key, a prompt, a message
or a model text, and it never holds a target or a threshold (docs/evaluation.md).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.context.analyzer import PROMPT_VERSION
from evals.metrics import analyzer_splits, flow_metrics, rag_splits
from evals.models import AnalyzerSuiteResult, RagSuiteResult

REPORT_VERSION = "1"
FAKE_NOTICE = (
    "Fake mode replays recorded outputs: a harness self-test. These numbers are not model quality."
)
DEFERRED = [
    {"metric": "tool_selection_accuracy", "reason": "needs the workflow (RF-09)"},
    {"metric": "resolution_rate", "reason": "needs the workflow (RF-09)"},
    {"metric": "tool_success_rate", "reason": "MCP is faked in evals"},
    {"metric": "argument_accuracy", "reason": "MCP is faked in evals"},
]
BASELINE_NAME = "baseline"


class ReportError(Exception):
    """The report cannot be written as asked (baseline rules). Nothing is written."""


def analyzer_section(result: AnalyzerSuiteResult) -> dict[str, Any]:
    cases = result.cases
    return {
        "status": result.status.status,
        "reason": result.status.reason,
        "cases": len(cases),
        "harness_errors": sum(1 for c in cases for r in c.repeats if r.error),
        "metrics": analyzer_splits(cases),
        "flow": flow_metrics(result.events),
        "case_results": [
            {"id": c.case_id, "split": c.split, "pass_rate": c.pass_rate, "pass_k": c.pass_k,
             "failed_graders": c.failed_graders,
             "analysis_status": sorted({r.analysis_status or "ERROR" for r in c.repeats})}
            for c in cases
        ],
    }


def rag_section(result: RagSuiteResult) -> dict[str, Any]:
    if result.status.status != "ok":
        return {"status": result.status.status, "reason": result.status.reason}
    return {
        "status": "ok", "cases": len(result.cases), "k": 3,
        "metrics": rag_splits(result.cases),
        "case_results": [
            {"id": c.case_id, "split": c.split, "recall": c.recall, "precision": c.precision,
             "isolation_violations": c.isolation_violations, "retrieved": list(c.retrieved),
             "passed": c.passed}
            for c in result.cases
        ],
    }


def build_report(
    *, llm_mode: str, provider: str, model: str, k: int, cost_cap_usd: float,
    dataset_version: str, commit: str, analyzer: AnalyzerSuiteResult | None,
    rag: RagSuiteResult | None, split: str = "all", now: datetime | None = None,
) -> dict[str, Any]:
    suites: dict[str, Any] = {}
    if analyzer is not None:
        suites["analyzer"] = analyzer_section(analyzer)
    if rag is not None:
        suites["rag"] = rag_section(rag)
    aborted = analyzer is not None and analyzer.status.status == "aborted_cost_cap"
    stamp = (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")
    report: dict[str, Any] = {
        "report_version": REPORT_VERSION,
        "status": "aborted_cost_cap" if aborted else "ok",
        "created_at": stamp, "commit": commit, "llm_mode": llm_mode, "provider": provider,
        "model": model, "prompt_version": PROMPT_VERSION, "dataset_version": dataset_version,
        "k": k, "split": split, "cost_cap_usd": cost_cap_usd,
        "cost_usd": analyzer.cost_usd if analyzer is not None else 0.0,
        "calls": analyzer.calls if analyzer is not None else 0,
        "suites": suites, "deferred": DEFERRED,
    }
    if llm_mode == "fake":
        report["notice"] = FAKE_NOTICE
    return report


def _cell(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def _metric_table(metrics: dict[str, dict[str, Any]]) -> list[str]:
    names = [n for n in metrics["all"] if n != "cases"]
    lines = ["| metric | tune | heldout | all |", "|---|---|---|---|"]
    lines.append("| cases | " + " | ".join(_cell(metrics[s]["cases"]) for s in
                                           ("tune", "heldout", "all")) + " |")
    for name in names:
        row = " | ".join(_cell(metrics[s][name]) for s in ("tune", "heldout", "all"))
        lines.append(f"| {name} | {row} |")
    return lines


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Eval report ({report['llm_mode']})", "",
        f"- status: {report['status']}", f"- created: {report['created_at']}",
        f"- commit: {report['commit']}", f"- model: {report['model']} ({report['provider']})",
        f"- prompt version: {report['prompt_version']}",
        f"- dataset version: {report['dataset_version']}", f"- k: {report['k']}",
        f"- split: {report['split']}",
        f"- cost: {_cell(report['cost_usd'])} USD of {report['cost_cap_usd']} cap, "
        f"{report['calls']} calls", "",
    ]
    if "notice" in report:
        lines += [f"> {report['notice']}", ""]
    analyzer = report["suites"].get("analyzer")
    if analyzer is not None:
        lines += ["## Analyzer", "", f"Status: {analyzer['status']}"
                  + (f" ({analyzer['reason']})" if analyzer.get("reason") else ""),
                  f"Cases: {analyzer['cases']}, harness errors: {analyzer['harness_errors']}", ""]
        lines += _metric_table(analyzer["metrics"])
        lines += ["", "Flow (LLM step): " + ", ".join(
            f"{k}={_cell(v)}" for k, v in analyzer["flow"].items()), ""]
        failing = [c for c in analyzer["case_results"] if c["failed_graders"]]
        lines += ["### Cases with a failed grader", ""]
        lines += [f"- {c['id']} ({c['split']}): pass rate {_cell(c['pass_rate'])}, "
                  f"{', '.join(c['failed_graders'])}" for c in failing] or ["- none"]
        lines.append("")
    rag = report["suites"].get("rag")
    if rag is not None:
        lines += ["## RAG", "", f"Status: {rag['status']}"
                  + (f" ({rag['reason']})" if rag.get("reason") else ""), ""]
        if rag["status"] == "ok":
            lines += _metric_table(rag["metrics"])
            lines += ["", "### Cases that did not pass", ""]
            lines += [f"- {c['id']} ({c['split']}): retrieved {', '.join(c['retrieved']) or 'none'}"
                      for c in rag["case_results"] if not c["passed"]] or ["- none"]
            lines.append("")
    lines += ["## Deferred metrics", ""]
    lines += [f"- {d['metric']}: {d['reason']}" for d in report["deferred"]]
    lines.append("")
    return "\n".join(lines)


def check_baseline(report: dict[str, Any], out_dir: Path, force: bool) -> None:
    if report["llm_mode"] != "real":
        raise ReportError("a baseline needs a real-model run")
    if report["status"] != "ok":
        raise ReportError("an aborted run cannot be a baseline")
    if not force and ((out_dir / f"{BASELINE_NAME}.json").exists()
                      or (out_dir / f"{BASELINE_NAME}.md").exists()):
        raise ReportError("a baseline already exists; pass --force to replace it")


def write_report(
    report: dict[str, Any], out_dir: Path, baseline: bool = False, force: bool = False
) -> list[Path]:
    """Write `<timestamp>-<mode>.json` and `.md`; with `baseline`, also `baseline.json/.md`."""
    if baseline:
        check_baseline(report, out_dir, force)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = str(report["created_at"]).replace("-", "").replace(":", "")
    base = f"{stamp}-{report['llm_mode']}"
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    markdown = render_markdown(report)
    names = [base] + ([BASELINE_NAME] if baseline else [])
    written: list[Path] = []
    for name in names:
        for suffix, content in ((".json", text), (".md", markdown)):
            path = out_dir / f"{name}{suffix}"
            path.write_text(content, encoding="utf-8")
            written.append(path)
    return written


def metric_lines(report: dict[str, Any]) -> Sequence[str]:
    """A short per-metric table of the `all` split for the terminal."""
    lines: list[str] = []
    for suite, section in report["suites"].items():
        if section["status"] not in ("ok", "aborted_cost_cap") or "metrics" not in section:
            lines.append(f"{suite}: {section['status']} ({section.get('reason')})")
            continue
        lines.append(f"{suite}: {section['status']}")
        lines += [f"  {k}: {_cell(v)}" for k, v in section["metrics"]["all"].items()]
    return lines
