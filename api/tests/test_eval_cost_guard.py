"""AC-10 (fake half): the cost cap is enforced before each call and unknown cost aborts."""

from __future__ import annotations

import json

import pytest

from evals.__main__ import main
from evals.analyzer_run import run_analyzer_suite
from evals.budget import MAX_COST_CAP_USD, CostCapReached, CostGuard, CostUnknown
from evals.dataset import load_dataset
from tests.eval_support import priced_client, temp_dir

RECORDED = load_dataset().recorded["an-01-happy-reduce"][0]
REAL_ENV = {"OPENROUTER_API_KEY": "sk-test-not-a-real-key", "LLM_MODEL": "priced-model",
            "LIVE_APPROVED": "1"}


async def test_run_aborts_before_exceeding_cap() -> None:
    data = load_dataset()
    client = priced_client(RECORDED, cost=0.1)
    guard = CostGuard(0.25)
    result = await run_analyzer_suite(data, lambda case, repeat: client, 3, guard)
    assert result.status.status == "aborted_cost_cap"
    assert guard.spent_usd <= 0.25 and guard.calls == 2  # the third call was refused
    assert client.arrivals == 2
    assert result.cost_usd is not None and result.cost_usd <= 0.25


async def test_unknown_cost_aborts_real_mode() -> None:
    data = load_dataset()
    client = priced_client(RECORDED, cost=None)
    result = await run_analyzer_suite(data, lambda case, repeat: client, 1, CostGuard(0.25))
    assert result.status.status == "aborted_cost_cap"
    assert result.status.reason is not None and "cost" in result.status.reason
    assert client.arrivals == 1  # stopped right after the first unaccounted call


def test_cap_above_maximum_is_rejected(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(ValueError):
        CostGuard(MAX_COST_CAP_USD + 0.01)
    with pytest.raises(ValueError):
        CostGuard(0)
    with temp_dir() as out:
        assert main(["--cost-cap", "0.5", "--out", str(out)], env={}) == 2
        assert not list(out.iterdir())  # nothing written
    assert "--cost-cap" in capsys.readouterr().err


async def test_fake_mode_ignores_cap() -> None:
    guard = CostGuard(0.01, enforce=False)
    guard.record(5.0)
    guard.record(None)  # no cost in fake mode: fine
    guard.check()  # never raises
    assert guard.calls == 2
    enforcing = CostGuard(0.01)
    enforcing.record(0.01)
    with pytest.raises(CostCapReached):
        enforcing.check()
    with pytest.raises(CostUnknown):
        CostGuard(0.25).record(None)


def test_aborted_run_writes_partial_report_and_exit_3(capsys: pytest.CaptureFixture[str]) -> None:
    client = priced_client(RECORDED, cost=0.1)
    with temp_dir() as out:
        code = main(
            ["--llm", "real", "--suite", "analyzer", "--k", "1", "--cost-cap", "0.25",
             "--out", str(out)],
            env=REAL_ENV, client=client,
        )
        files = sorted(out.glob("*-real.json"))
        assert code == 3 and len(files) == 1
        report = json.loads(files[0].read_text(encoding="utf-8"))
        assert report["status"] == "aborted_cost_cap" and report["llm_mode"] == "real"
        assert report["cost_usd"] <= 0.25 and report["calls"] == 2
        assert report["suites"]["analyzer"]["cases"] == 1  # finished cases are kept, the cut one dropped
        assert files[0].with_suffix(".md").exists()
        assert not (out / "baseline.json").exists()
    shown = capsys.readouterr()
    assert REAL_ENV["OPENROUTER_API_KEY"] not in shown.out + shown.err
