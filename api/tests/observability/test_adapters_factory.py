import importlib
import subprocess
import sys
from pathlib import Path

import pytest

from app.config import load_settings
from app.errors import ConfigError
from app.llm import FakeLLMClient
from app.observability import NullObserver
from app.observability import adapters as adapters_module
from app.observability.adapters import build_observer, wrap_llm

DB = "postgresql://app_rw:pw@localhost:5432/db"
ROOT = Path(__file__).resolve().parents[3]


def test_flags_off_return_inputs_and_import_nothing() -> None:
    code = (
        "import sys\n"
        "from app.config import load_settings\n"
        "from app.llm import FakeLLMClient\n"
        "from app.observability import NullObserver\n"
        "from app.observability.adapters import build_observer, wrap_llm\n"
        "s = load_settings({'DATABASE_URL': 'postgresql://u:p@h/d'})\n"
        "o, c = NullObserver(), FakeLLMClient('x')\n"
        "assert build_observer(s, o) is o and wrap_llm(s, c) is c\n"
        "bad = [m for m in sys.modules if m.split('.')[0] in ('opentelemetry', 'langfuse')]\n"
        "assert not bad, bad\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT / "api", capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr


def test_flags_off_identity_in_process() -> None:
    settings = load_settings({"DATABASE_URL": DB})
    obs, client = NullObserver(), FakeLLMClient("x")
    assert build_observer(settings, obs) is obs
    assert wrap_llm(settings, client) is client


@pytest.mark.parametrize("flag", ["otel", "langfuse"])
def test_missing_package_raises_config_error_with_hint(
    flag: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = importlib.import_module

    def broken(name: str, *args: object, **kwargs: object) -> object:
        if name.split(".")[0] in ("opentelemetry", "langfuse"):
            raise ImportError(name)
        return real(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(adapters_module.importlib, "import_module", broken)
    env = (
        {"OTEL_ENABLED": "true", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4318"}
        if flag == "otel"
        else {
            "LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "pk-x", "LANGFUSE_SECRET_KEY": "sk-x",
        }
    )
    settings = load_settings({"DATABASE_URL": DB, **env})
    with pytest.raises(ConfigError, match="uv sync --extra observability") as info:
        if flag == "otel":
            build_observer(settings, NullObserver())
        else:
            wrap_llm(settings, FakeLLMClient("x"))
    assert "sk-x" not in str(info.value)


def test_env_example_lists_adapter_variables() -> None:
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    names = {line.split("=", 1)[0] for line in text.splitlines() if "=" in line}
    for name in (
        "OTEL_ENABLED", "OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_SERVICE_NAME", "LANGFUSE_ENABLED",
        "LANGFUSE_HOST", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY",
    ):
        assert name in names, name
    assert "LANGFUSE_SECRET_KEY=\n" in text.replace("\r\n", "\n")


def test_flag_off_returns_inputs_unchanged() -> None:
    """RF-16 AC-1: with every flag off the factories hand back what they were given."""
    settings = load_settings({"DATABASE_URL": DB, "LOG_PAYLOADS": "true"})
    obs, client = NullObserver(), FakeLLMClient("x")
    assert build_observer(settings, obs) is obs
    assert wrap_llm(settings, client) is client


def test_langfuse_flag_adds_the_trace_observer_without_building_a_client() -> None:
    """RF-16: flag on adds the trace observer; the SDK client is only built on the first turn."""
    from app.observability.langfuse_trace import LangfuseTraceObserver, LangfuseTraceSink

    settings = load_settings({
        "DATABASE_URL": DB, "LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "pk-f",
        "LANGFUSE_SECRET_KEY": "sk-f",
    })
    base = NullObserver()
    observer = build_observer(settings, base)
    members = observer.members  # type: ignore[attr-defined]
    assert members[0] is base and isinstance(members[1], LangfuseTraceObserver)
    assert isinstance(members[1]._sink, LangfuseTraceSink) and members[1]._sink._client is None


def test_langfuse_flag_without_the_package_raises_config_error_for_the_observer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = importlib.import_module

    def broken(name: str, *args: object, **kwargs: object) -> object:
        if name.split(".")[0] == "langfuse":
            raise ImportError(name)
        return real(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(adapters_module.importlib, "import_module", broken)
    settings = load_settings({
        "DATABASE_URL": DB, "LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "pk-f",
        "LANGFUSE_SECRET_KEY": "sk-f",
    })
    with pytest.raises(ConfigError, match="uv sync --extra observability"):
        build_observer(settings, NullObserver())
