"""AC-10 (fake half): real mode is gated by the process environment and never leaks the key."""

from __future__ import annotations

import pytest

from app.llm import FakeLLMClient
from evals.__main__ import ENV_FILE_KEYS, main, read_env_file
from tests.eval_support import priced, temp_dir

KEY = "sk-test-not-a-real-key"


def test_real_mode_requires_key_model_and_live_approved(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with temp_dir() as out:
        base = ["--llm", "real", "--out", str(out)]
        assert main(base, env={}) == 2
        first = capsys.readouterr().err
        assert "OPENROUTER_API_KEY" in first and "LLM_MODEL" in first and "LIVE_APPROVED" in first
        assert main(base, env={"OPENROUTER_API_KEY": KEY, "LLM_MODEL": "m"}) == 2
        second = capsys.readouterr().err
        assert "LIVE_APPROVED" in second and "OPENROUTER_API_KEY" not in second
        assert KEY not in second  # the message names a variable, never a value
        assert main(base, env={"OPENROUTER_API_KEY": KEY, "LIVE_APPROVED": "1"}) == 2
        assert "LLM_MODEL" in capsys.readouterr().err
        assert not list(out.iterdir())  # nothing ran, nothing was written


def test_llm_variables_in_env_file_are_ignored(capsys: pytest.CaptureFixture[str]) -> None:
    with temp_dir() as out:
        env_file = out / "env"
        env_file.write_text(
            f"OPENROUTER_API_KEY={KEY}\nLLM_MODEL=m\nLIVE_APPROVED=1\nDATABASE_URL=postgresql://u@h/d\n"
            "EMBEDDING_MODEL=some/model\nOTHER=1\n", encoding="utf-8",
        )
        values = read_env_file(env_file)
        assert set(values) == {"DATABASE_URL", "EMBEDDING_MODEL"} <= set(ENV_FILE_KEYS)
        code = main(["--llm", "real", "--env-file", str(env_file), "--out", str(out / "r")], env={})
        assert code == 2
    assert KEY not in capsys.readouterr().err


def test_key_never_in_report_or_output(capsys: pytest.CaptureFixture[str]) -> None:
    env = {"OPENROUTER_API_KEY": KEY, "LLM_MODEL": "priced-model", "LIVE_APPROVED": "1"}
    client = FakeLLMClient(priced("{}", cost=0.001), model="priced-model")
    with temp_dir() as out:
        code = main(
            ["--llm", "real", "--suite", "analyzer", "--k", "1", "--split", "heldout",
             "--out", str(out)],
            env=env, client=client,
        )
        assert code == 0
        written = [p.read_text(encoding="utf-8") for p in out.iterdir()]
        assert len(written) == 2 and all(KEY not in text for text in written)
        assert all("priced-model" in text for text in written)
    shown = capsys.readouterr()
    assert KEY not in shown.out + shown.err
