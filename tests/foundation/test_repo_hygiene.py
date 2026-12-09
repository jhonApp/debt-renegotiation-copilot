import subprocess

from conftest import ROOT, load_env

REQUIRED_VARIABLES = {
    "OPENROUTER_API_KEY", "LLM_MODEL", "LLM_PROVIDER", "LLM_BASE_URL", "DATABASE_URL",
    "MCP_SERVER_URL", "LOG_PAYLOADS", "OTEL_ENABLED", "LANGFUSE_ENABLED",
    "LLM_TIMEOUT_S", "MCP_TIMEOUT_S", "DB_TIMEOUT_S", "BALANCE_MAX_AGE_HOURS",
    "POSTGRES_PORT", "MCP_PORT", "API_PORT", "WEB_PORT",
    "CORS_ALLOW_ORIGINS", "DEBUG_ROUTES_ENABLED", "RAG_AUTO_INGEST", "RAG_DOCS_DIR",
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


def test_compose_wires_the_api_demo_variables():
    text = _compose_text()
    for name in ("CORS_ALLOW_ORIGINS", "DEBUG_ROUTES_ENABLED", "RAG_AUTO_INGEST", "RAG_DOCS_DIR",
                 "EMBEDDING_CACHE_DIR"):
        assert re.search(rf"^      {name}:", text, re.M), f"{name} missing in the api service"
    assert "./db/seed/docs:/app/seed-docs:ro" in text, "seed corpus must be mounted read-only"
    assert re.search(r"^  modelcache:\s*$", text, re.M), "named volume for the model cache"
    values = load_env(ROOT / ".env.example")
    assert values["DEBUG_ROUTES_ENABLED"] == "true" and values["RAG_AUTO_INGEST"] == "true"


def test_make_up_migrates_before_the_api_starts():
    """The api needs the app_rw role (created by the migrations) to open its pool at startup."""
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    recipe = re.search(r"^up:.*\n((?:\t.*\n)+)", text, re.M)
    assert recipe, "up target missing"
    lines = [line.strip() for line in recipe.group(1).splitlines()]
    first_up = next(i for i, line in enumerate(lines) if "up -d" in line)
    migrate = next(i for i, line in enumerate(lines) if "migrate" in line)
    full_up = max(i for i, line in enumerate(lines) if "up -d" in line)
    assert "postgres" in lines[first_up] and first_up < migrate < full_up, lines


def test_web_build_arg_in_compose_and_dockerfile():
    """RF-11: the browser calls the API at a build-time URL, so both files must carry the arg."""
    compose = _compose_text()
    assert re.search(r"^        VITE_API_BASE_URL: .*API_PORT", compose, re.M), "compose build arg"
    dockerfile = (ROOT / "web" / "Dockerfile").read_text(encoding="utf-8")
    arg = dockerfile.index("ARG VITE_API_BASE_URL")
    assert arg < dockerfile.index("RUN npm run build"), "the arg must precede the build"
    assert "ENV VITE_API_BASE_URL" in dockerfile
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "npm test" in ci, "the CI web job must run the web tests"


def test_compose_forwards_observability_variables_without_secrets():
    """The RF-10 adapters can only be enabled in compose if the api receives the variables."""
    compose = _compose_text()
    for name in ("OTEL_ENABLED", "OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_SERVICE_NAME",
                 "LANGFUSE_ENABLED", "LANGFUSE_HOST", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        assert re.search(rf"^      {name}: \$\{{{name}:-[^}}]*\}}\s*$", compose, re.M), name
    assert re.search(r"^      OTEL_ENABLED: \$\{OTEL_ENABLED:-false\}", compose, re.M)
    assert re.search(r"^      LANGFUSE_ENABLED: \$\{LANGFUSE_ENABLED:-false\}", compose, re.M)
    for key in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        assert f"{key}: ${{{key}:-}}" in compose, f"{key} must default to empty"


def test_api_uv_extras_build_arg_in_compose_and_dockerfile():
    compose = _compose_text()
    assert re.search(r"^        UV_EXTRAS: \$\{API_UV_EXTRAS:-\}", compose, re.M), "compose build arg"
    dockerfile = (ROOT / "api" / "Dockerfile").read_text(encoding="utf-8")
    assert 'ARG UV_EXTRAS=""' in dockerfile, "default must be no extras"
    assert dockerfile.index("ARG UV_EXTRAS") < dockerfile.index("uv sync --frozen --no-dev ${UV_EXTRAS}")
    assert "API_UV_EXTRAS" in (ROOT / ".env.example").read_text(encoding="utf-8")
