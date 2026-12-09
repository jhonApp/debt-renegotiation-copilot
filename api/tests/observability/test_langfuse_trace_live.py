"""RF-16 live check (AC-12): a recorded turn is sent to Langfuse and read back as a tree.

Skipped unless LIVE_APPROVED=1 and the Langfuse keys and host are in the process environment (the
owner's US project, https://us.cloud.langfuse.com). It never reads an env file and never prints a
key. No model is called, so the cost is US$ 0. The check itself is `live_trace_check.py`, which also
runs without pytest inside the api container (docs/observability.md).
"""

from __future__ import annotations

import os

import pytest

from tests.observability.live_trace_check import NEEDED, approved, run_live_check

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not approved(os.environ),
        reason=f"live check: needs {', '.join(NEEDED)} and LIVE_APPROVED=1 in the environment",
    ),
]


def test_live_trace_tree_in_langfuse() -> None:
    evidence = run_live_check(os.environ)
    print(evidence)  # trace id, session id, observation names with parents, score names, URL
