"""RF-14 AC-1, AC-2, AC-3, AC-9 and the RF-12/RF-10 hand-off: the CLI with the sync, fakes only."""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from app.observability import adapters
from evals import __main__ as cli
from evals.__main__ import main
from evals.dataset import DEFAULT_ROOT, load_dataset
from evals.langfuse_sync import LangfuseDatasetSink
from tests.eval_support import temp_dir
from tests.test_eval_langfuse_sync import FakeLangfuse

NO_ENV_FILE = ["--env-file", "does-not-exist.env"]
KEYS = {"LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "pk-test", "LANGFUSE_SECRET_KEY": "sk-test"}
API_DIR = Path(__file__).resolve().parents[1]
BASELINE_FILES = [DEFAULT_ROOT / "reports" / "baseline.json", DEFAULT_ROOT / "reports" / "baseline.md"]


@pytest.fixture
def fixed_report_time(monkeypatch: pytest.MonkeyPatch) -> None:
    real = cli.build_report
    fixed = datetime(2026, 12, 9, 15, 0, 0, tzinfo=UTC)
    monkeypatch.setattr(cli, "build_report", lambda **kw: real(**kw, now=fixed))
    monkeypatch.setattr(cli, "git_commit", lambda: "abc1234")


def _forbid_langfuse(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_import(name: str, *args: Any, **kwargs: Any) -> ModuleType:
        raise AssertionError(f"flag off must not import {name}")

    monkeypatch.setattr(cli, "preflight", no_import)
    monkeypatch.setattr(cli, "sync_to_langfuse", no_import)
    monkeypatch.setattr(LangfuseDatasetSink, "from_env", classmethod(no_import))


def _run(argv: list[str], env: Mapping[str, str], **kwargs: Any) -> tuple[int, str, dict[str, str]]:
    import io

    stream = io.StringIO()
    with temp_dir() as out:
        code = main([*NO_ENV_FILE, "--out", str(out), *argv], env=env, out=stream, **kwargs)
        files = {p.name: p.read_text(encoding="utf-8") for p in out.iterdir()}
    return code, stream.getvalue().replace(str(out), "<out>"), files


def test_flag_off_identical_to_rf12(
    monkeypatch: pytest.MonkeyPatch, fixed_report_time: None
) -> None:
    _forbid_langfuse(monkeypatch)
    runs = [_run(["--suite", "analyzer"], env) for env in ({}, {"LANGFUSE_ENABLED": "false"},
                                                           {"LANGFUSE_ENABLED": "no"})]
    assert runs[0][0] == 0 and "langfuse" not in runs[0][1]
    assert runs[0] == runs[1] == runs[2]
    assert sorted(runs[0][2]) == ["20261209T150000Z-fake.json", "20261209T150000Z-fake.md"]


def test_flag_off_never_imports_langfuse() -> None:
    code = "\n".join([
        "import io, sys, tempfile",
        f"sys.path.insert(0, {str(API_DIR)!r})",
        "from evals.__main__ import main",
        "with tempfile.TemporaryDirectory() as out:",
        "    rc = main(['--suite', 'analyzer', '--out', out, '--env-file', 'none.env'],",
        "              env={}, out=io.StringIO())",
        "loaded = [n for n in sys.modules if n == 'langfuse' or n.startswith('langfuse.')]",
        "assert rc == 0 and not loaded, (rc, loaded[:3])",
    ])
    done = subprocess.run([sys.executable, "-I", "-c", code], cwd=API_DIR, capture_output=True,
                          text=True, env=dict(os.environ))
    assert done.returncode == 0, done.stderr[-400:]


def test_committed_baseline_untouched(monkeypatch: pytest.MonkeyPatch) -> None:
    def digest() -> list[str]:
        return [hashlib.sha256(p.read_bytes()).hexdigest() for p in BASELINE_FILES]

    before = digest()
    with monkeypatch.context() as guarded:
        _forbid_langfuse(guarded)
        _run(["--suite", "analyzer"], {})
    client = FakeLangfuse()
    _run(["--suite", "analyzer"], KEYS, sink_factory=lambda env: LangfuseDatasetSink(client))
    assert digest() == before


def test_flag_on_package_missing_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real_import = importlib.import_module

    def guard(name: str, package: str | None = None) -> ModuleType:
        if name == "langfuse":
            raise ImportError("no langfuse")
        return real_import(name, package)

    monkeypatch.setattr(adapters.importlib, "import_module", guard)

    async def never(*a: Any, **k: Any) -> None:
        raise AssertionError("a suite ran")

    monkeypatch.setattr(cli, "run_suites", never)
    code, _, files = _run([], KEYS)
    assert code == 2 and not files
    assert "uv sync --extra observability" in capsys.readouterr().err


@pytest.mark.parametrize(("env", "named"), [
    ({**KEYS, "LANGFUSE_PUBLIC_KEY": ""}, "LANGFUSE_PUBLIC_KEY"),
    ({**KEYS, "LANGFUSE_SECRET_KEY": "  "}, "LANGFUSE_SECRET_KEY"),
    ({**KEYS, "LANGFUSE_HOST": "ftp://secret-host"}, "LANGFUSE_HOST"),
    ({**KEYS, "LANGFUSE_ENABLED": "sometimes"}, "LANGFUSE_ENABLED"),
])
def test_flag_on_missing_keys_or_bad_host_exits_2(
    env: dict[str, str], named: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, files = _run(["--suite", "analyzer"], env)
    err = capsys.readouterr().err
    assert code == 2 and not files and named in err
    for value in ("sk-test", "pk-test", "secret-host", "sometimes"):
        assert value not in err


def test_backend_failure_keeps_exit_code_and_reports(
    fixed_report_time: None, capsys: pytest.CaptureFixture[str]
) -> None:
    class Broken(FakeLangfuse):
        def create_dataset(self, **kwargs: Any) -> None:
            raise RuntimeError("secret backend text")

        def get_dataset(self, name: str) -> Any:
            raise ConnectionError("secret backend text")

    off = _run(["--suite", "analyzer"], {})
    capsys.readouterr()
    on = _run(["--suite", "analyzer"], KEYS, sink_factory=lambda env: LangfuseDatasetSink(Broken()))
    err = capsys.readouterr().err
    assert on[0] == off[0] == 0 and on[2] == off[2]
    assert "langfuse.sync_error RuntimeError" in err and "langfuse.sync_error ConnectionError" in err
    assert "secret backend text" not in err
    assert "synced 0 items, 0 runs" in on[1]


def test_sink_construction_failure_keeps_exit_code(capsys: pytest.CaptureFixture[str]) -> None:
    def boom(env: Mapping[str, str]) -> Any:
        raise ValueError("secret")

    code, _, files = _run(["--suite", "analyzer"], KEYS, sink_factory=boom)
    assert code == 0 and files
    assert "langfuse.sync_error ValueError" in capsys.readouterr().err


def test_handoff_rf12_report_reaches_fake_client() -> None:
    client = FakeLangfuse()
    host = "https://us.cloud.langfuse.com"
    code, shown, files = _run(
        [], {**KEYS, "LANGFUSE_HOST": host}, sink_factory=lambda env: LangfuseDatasetSink(client)
    )
    manifest = load_dataset().manifest
    report = json.loads(next(v for k, v in files.items() if k.endswith("-fake.json")))
    assert code == 0
    assert len(client.items) == manifest.analyzer_cases + manifest.rag_cases == 44
    runs = {x["dataset"]: x["kwargs"] for x in client.experiments}
    assert runs["itau-evals-analyzer"]["metadata"]["prompt_version"] == report["prompt_version"]
    rag_ok = report["suites"]["rag"]["status"] == "ok"
    assert ("itau-evals-rag" in runs) == rag_ok
    assert re.search(rf"langfuse: synced 44 items, {len(runs)} runs$", shown, re.MULTILINE)
    assert host not in shown and "langfuse.com" not in shown  # the host is never printed
    scored = {e.name for x in client.experiments for e in x["evaluations"]}
    assert {"pass_rate", "pass_k"} <= scored
