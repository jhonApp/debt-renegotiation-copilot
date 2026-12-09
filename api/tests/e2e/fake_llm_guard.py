"""Runtime guard of the fake-LLM API entry (`web_fake_api.py`)."""

from __future__ import annotations

import os
import sys

ENABLE_FLAG = "WEB_E2E_FAKE_LLM"


def require_fake_llm_flag(env: dict[str, str] | None = None) -> None:
    """Refuse to serve a fake model unless the operator asked for it explicitly."""
    if (os.environ if env is None else env).get(ENABLE_FLAG) != "1":
        sys.exit(f"refusing to start: this API answers with a fake model; set {ENABLE_FLAG}=1")
