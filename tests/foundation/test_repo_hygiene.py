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


import re


def _compose_text() -> str:
    return (ROOT / "docker-compose.yml").read_text(encoding="utf-8")


def test_compose_declares_four_services():
    text = _compose_text()
    for service in ("postgres", "mcp-server", "api", "web"):
        assert re.search(rf"^  {service}:\s*$", text, re.M), service


def test_compose_has_no_inline_secrets():
    for line in _compose_text().splitlines():
        if re.search(r"(PASSWORD|API_KEY|TOKEN|SECRET)\w*\s*:", line):
            assert "${" in line, f"inline secret value: {line.strip()}"
    assert "sk-" not in _compose_text()
    for line in _compose_text().splitlines():
        match = re.search(r"postgresql://\w+:([^@]+)@", line)
        if match:
            assert match.group(1).startswith("${"), "password in a URL must come from the environment"
