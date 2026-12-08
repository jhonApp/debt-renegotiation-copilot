"""`make live` guard (AC-19): refuses without key, model and approval; no network is touched."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "live-check.sh"
NEEDED = ("OPENROUTER_API_KEY", "LLM_MODEL", "LIVE_APPROVED")



def find_bash() -> str | None:
    """A working bash: on Windows `bash` may be the WSL launcher, so probe the candidates."""
    candidates = [shutil.which("bash")]
    git = shutil.which("git")
    if git:
        candidates.append(str(Path(git).resolve().parents[1] / "bin" / "bash.exe"))
    for candidate in candidates:
        if not candidate:
            continue
        try:
            probe = subprocess.run(
                [candidate, "-c", "echo ok"], capture_output=True, text=True, timeout=20
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if probe.stdout.strip() == "ok":
            return candidate
    return None


BASH = find_bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="needs a working bash")


def run_guard(**env: str) -> subprocess.CompletedProcess[str]:
    clean = {k: v for k, v in os.environ.items() if k not in NEEDED}
    clean.update(env)
    return subprocess.run(
        [str(BASH), SCRIPT.as_posix()], capture_output=True, text=True, env=clean, timeout=60
    )


def test_make_live_refuses_without_approval() -> None:
    result = run_guard()
    assert result.returncode == 1
    for name in ("OPENROUTER_API_KEY", "LLM_MODEL", "LIVE_APPROVED=1"):
        assert name in result.stdout
    assert "passed" not in result.stdout  # pytest never started


@pytest.mark.parametrize(
    "env",
    [
        {"OPENROUTER_API_KEY": "sk-fake-1", "LLM_MODEL": "m/x"},  # no approval
        {"OPENROUTER_API_KEY": "sk-fake-1", "LIVE_APPROVED": "1"},  # no model
        {"LLM_MODEL": "m/x", "LIVE_APPROVED": "1"},  # no key
        {"OPENROUTER_API_KEY": "sk-fake-1", "LLM_MODEL": "m/x", "LIVE_APPROVED": "yes"},
    ],
)
def test_each_condition_is_required_and_values_are_not_printed(env: dict[str, str]) -> None:
    result = run_guard(**env)
    assert result.returncode == 1
    assert "sk-fake-1" not in result.stdout + result.stderr
    assert "m/x" not in result.stdout + result.stderr


def test_makefile_target_runs_only_the_live_script() -> None:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "scripts/live-check.sh" in text
    assert "not implemented until RF-09" not in text
    script = SCRIPT.read_text(encoding="utf-8")
    assert "tests/e2e/test_demo_scenarios_live.py" in script and "-m live" in script
