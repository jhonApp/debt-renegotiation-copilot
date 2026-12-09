"""The fake-LLM API entry must not start without the explicit WEB_E2E_FAKE_LLM=1 flag."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.e2e.fake_llm_guard import ENABLE_FLAG, require_fake_llm_flag


def test_guard_refuses_without_flag() -> None:
    with pytest.raises(SystemExit):
        require_fake_llm_flag({})


@pytest.mark.parametrize("value", ["0", "true", ""])
def test_guard_refuses_other_values(value: str) -> None:
    with pytest.raises(SystemExit):
        require_fake_llm_flag({ENABLE_FLAG: value})


def test_guard_accepts_flag() -> None:
    require_fake_llm_flag({ENABLE_FLAG: "1"})


def test_module_exits_when_imported_without_flag() -> None:
    env = {k: v for k, v in os.environ.items() if k != ENABLE_FLAG}
    api_dir = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, "-c", "import tests.e2e.web_fake_api"],
        cwd=api_dir, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode != 0
    assert ENABLE_FLAG in result.stderr
