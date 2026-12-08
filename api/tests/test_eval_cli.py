"""AC-9, AC-11 and AC-12: the CLI, `make evals` and the size rule."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from evals import __main__ as cli
from evals.__main__ import main
from evals.dataset import REPO_ROOT, load_dataset
from tests.eval_support import temp_dir

NO_ENV_FILE = ["--env-file", "does-not-exist.env"]


def test_cli_default_runs_fake_all_suites(capsys: pytest.CaptureFixture[str]) -> None:
    with temp_dir() as out:
        assert main([*NO_ENV_FILE, "--out", str(out)], env={}) == 0
        files = sorted(p.name for p in out.iterdir())
        report = json.loads(next(out.glob("*-fake.json")).read_text(encoding="utf-8"))
    assert len(files) == 2 and files[0].endswith("-fake.json")
    assert report["llm_mode"] == "fake" and report["suites"]["analyzer"]["status"] == "ok"
    assert report["suites"]["rag"]["status"] == "skipped"  # no database configured
    assert "DATABASE_URL" in report["suites"]["rag"]["reason"]
    shown = capsys.readouterr().out
    assert "report:" in shown and "intent_accuracy" in shown and "rag: skipped" in shown


def test_cli_usage_errors_exit_2(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    with temp_dir() as out:
        bad = [["--k", "0"], ["--k", "11"], ["--cost-cap", "0.3"], ["--baseline"],
               ["--suite", "nothing"], ["--no-such-flag"], ["--llm", "real"]]
        for args in bad:
            assert main([*args, "--out", str(out)], env={}) == 2, args
        dataset = load_dataset()
        monkeypatch.setattr(cli, "load_dataset", lambda: dataclasses.replace(dataset, recorded={}))
        assert main(["--suite", "analyzer", "--out", str(out)], env={}) == 2
        assert "an-01-happy-reduce" in capsys.readouterr().err
        assert not list(out.iterdir())


def test_exit_code_zero_when_cases_fail() -> None:
    with temp_dir() as out:
        code = main(["--suite", "analyzer", "--out", str(out)], env={})
        report = json.loads(next(out.glob("*-fake.json")).read_text(encoding="utf-8"))
    failing = [c for c in report["suites"]["analyzer"]["case_results"] if c["failed_graders"]]
    assert failing and code == 0  # the recorded defects fail, the harness still ran


def test_makefile_evals_target_does_not_require_key() -> None:
    lines = (REPO_ROOT / "Makefile").read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("evals:"))
    block = "\n".join(lines[start:start + 3])
    assert "python -m evals" in block and "EVALS_ARGS" in block
    assert "OPENROUTER" not in block and "not implemented" not in block
    assert "env-check" not in lines[start]
    lint = next(line for line in lines if "ruff check" in line)
    assert "evals" in lint and "mypy --strict app evals" in lint


def test_no_eval_file_over_400_lines() -> None:
    api = Path(__file__).resolve().parents[1]
    files = [*(api / "evals").glob("*.py"), *api.glob("tests/test_eval_*.py"),
             api / "tests" / "eval_support.py", api / "tests" / "test_baseline_live.py"]
    assert len(files) > 10
    for path in files:
        if path.exists():
            assert len(path.read_text(encoding="utf-8").splitlines()) <= 400, path.name
