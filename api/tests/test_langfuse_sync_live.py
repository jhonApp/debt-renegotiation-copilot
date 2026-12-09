"""RF-14 live check: owner-approved sync to Langfuse with recorded outputs (no model call).

Skipped unless LIVE_APPROVED=1 and the LANGFUSE_* variables are in the process environment.
Never reads an env file and never prints a key. Evidence: dataset and run names, item and score
counts.
"""

from __future__ import annotations

import io
import os

import pytest

from evals.__main__ import main
from tests.eval_support import temp_dir

NEEDED = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")
pytestmark = pytest.mark.skipif(
    os.environ.get("LIVE_APPROVED") != "1" or not all(os.environ.get(n) for n in NEEDED),
    reason="live check: needs LIVE_APPROVED=1 and the LANGFUSE_* keys in the environment",
)


def test_live_sync_to_langfuse() -> None:
    from langfuse import Langfuse

    env = {**os.environ, "LANGFUSE_ENABLED": "true"}
    env.setdefault("LANGFUSE_HOST", "https://us.cloud.langfuse.com")
    stream = io.StringIO()
    with temp_dir() as out:
        code = main(["--suite", "analyzer", "--out", str(out), "--env-file", "none.env"],
                    env=env, out=stream)
    assert code == 0 and "langfuse: synced" in stream.getvalue()
    client = Langfuse(
        public_key=env["LANGFUSE_PUBLIC_KEY"], secret_key=env["LANGFUSE_SECRET_KEY"],
        base_url=env["LANGFUSE_HOST"],
    )
    dataset = client.get_dataset("itau-evals-analyzer")
    assert len(dataset.items) == 24
    assert all(i.id.startswith("analyzer--") for i in dataset.items)
    runs = [r for r in client.api.datasets.get_runs(dataset_name="itau-evals-analyzer").data]
    assert runs and any((r.metadata or {}).get("prompt_version") for r in runs)
