import subprocess
import sys
from pathlib import Path

API = Path(__file__).resolve().parents[1]


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", *args], cwd=API, capture_output=True, text=True, timeout=300
    )


def test_ruff_and_mypy_pass() -> None:
    ruff = run("ruff", "check", "app", "tests", "evals")
    assert ruff.returncode == 0, ruff.stdout + ruff.stderr
    mypy = run("mypy", "--strict", "app", "evals")
    assert mypy.returncode == 0, mypy.stdout + mypy.stderr
