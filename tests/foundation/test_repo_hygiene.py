import subprocess

from conftest import ROOT, load_env

REQUIRED_VARIABLES = {
    "OPENROUTER_API_KEY", "LLM_MODEL", "LLM_PROVIDER", "LLM_BASE_URL", "DATABASE_URL",
    "MCP_SERVER_URL", "LOG_PAYLOADS", "OTEL_ENABLED", "LANGFUSE_ENABLED",
    "LLM_TIMEOUT_S", "MCP_TIMEOUT_S", "DB_TIMEOUT_S", "BALANCE_MAX_AGE_HOURS",
    "POSTGRES_PORT", "MCP_PORT", "API_PORT", "WEB_PORT",
}


def test_env_example_has_required_variables():
    values = load_env(ROOT / ".env.example")
    missing = REQUIRED_VARIABLES - values.keys()
    assert not missing, f"missing from .env.example: {sorted(missing)}"
    assert values["OPENROUTER_API_KEY"] == "", "no real key may be shipped"
    assert values["LOG_PAYLOADS"] == "false"
    assert values["OTEL_ENABLED"] == "false" and values["LANGFUSE_ENABLED"] == "false"


def test_env_files_are_gitignored():
    for name in (".env", ".env.local", ".env.production"):
        result = subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT)
        assert result.returncode == 0, f"{name} is not ignored"
    result = subprocess.run(["git", "check-ignore", "-q", ".env.example"], cwd=ROOT)
    assert result.returncode == 1, ".env.example must stay tracked"
