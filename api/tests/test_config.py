import pytest

from app.config import load_settings
from app.errors import ConfigError

DB = "postgresql://app_rw:secret-pw@localhost:5432/db"


def test_load_defaults() -> None:
    s = load_settings({"DATABASE_URL": DB})
    assert s.mcp_server_url == "http://localhost:8081"
    assert s.mcp_endpoint == "http://localhost:8081/mcp"
    assert s.mcp_timeout_s == 10.0
    assert s.mcp_max_retries == 2
    assert s.db_timeout_s == 5.0
    assert s.log_payloads is False
    assert "secret-pw" not in repr(s)


def test_values_are_read_from_the_environment() -> None:
    s = load_settings({
        "DATABASE_URL": DB, "MCP_SERVER_URL": "http://mcp:8081/", "MCP_TIMEOUT_S": "2.5",
        "MCP_MAX_RETRIES": "0", "DB_TIMEOUT_S": "1", "LOG_PAYLOADS": "true",
    })
    assert (s.mcp_endpoint, s.mcp_timeout_s, s.mcp_max_retries, s.db_timeout_s, s.log_payloads) == (
        "http://mcp:8081/mcp", 2.5, 0, 1.0, True,
    )


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"DATABASE_URL": "mysql://x"},
        {"DATABASE_URL": DB, "MCP_SERVER_URL": "ftp://x"},
        {"DATABASE_URL": DB, "MCP_TIMEOUT_S": "abc"},
        {"DATABASE_URL": DB, "MCP_TIMEOUT_S": "0"},
        {"DATABASE_URL": DB, "MCP_TIMEOUT_S": "-1"},
        {"DATABASE_URL": DB, "MCP_MAX_RETRIES": "-1"},
        {"DATABASE_URL": DB, "MCP_MAX_RETRIES": "99"},
        {"DATABASE_URL": DB, "MCP_MAX_RETRIES": "1.5"},
        {"DATABASE_URL": DB, "DB_TIMEOUT_S": "0"},
        {"DATABASE_URL": DB, "LOG_PAYLOADS": "maybe"},
    ],
)
def test_invalid_values_raise(env: dict[str, str]) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings(env)
    assert "secret-pw" not in str(info.value)


def test_rag_settings_defaults() -> None:
    s = load_settings({"DATABASE_URL": DB})
    assert s.embedding_model == "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    assert s.embedding_cache_dir is None and s.rag_top_k == 3
    custom = load_settings({
        "DATABASE_URL": DB, "EMBEDDING_MODEL": "other/model", "EMBEDDING_CACHE_DIR": "/tmp/m",
        "RAG_TOP_K": "5",
    })
    assert (custom.embedding_model, custom.embedding_cache_dir, custom.rag_top_k) == (
        "other/model", "/tmp/m", 5,
    )
    assert load_settings({"DATABASE_URL": DB, "EMBEDDING_CACHE_DIR": "  "}).embedding_cache_dir is None


@pytest.mark.parametrize("value", ["0", "11", "-1", "abc", "2.5"])
def test_invalid_rag_settings_raise(value: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings({"DATABASE_URL": DB, "RAG_TOP_K": value})
    assert "RAG_TOP_K" in str(info.value)


def test_llm_settings_optional_and_repr_hides_key() -> None:
    s = load_settings({"DATABASE_URL": DB})
    assert s.openrouter_api_key is None and s.llm_model is None
    assert (s.llm_provider, s.llm_base_url) == ("openrouter", "https://openrouter.ai/api/v1")
    assert (s.llm_timeout_s, s.llm_max_retries) == (60.0, 1)
    full = load_settings({
        "DATABASE_URL": DB, "OPENROUTER_API_KEY": "sk-or-SECRET", "LLM_MODEL": "vendor/m",
        "LLM_TIMEOUT_S": "30", "LLM_MAX_RETRIES": "3", "LLM_BASE_URL": "http://localhost:9/v1",
    })
    assert full.openrouter_api_key == "sk-or-SECRET" and full.llm_model == "vendor/m"
    assert (full.llm_timeout_s, full.llm_max_retries) == (30.0, 3)
    assert "sk-or-SECRET" not in repr(full) and "secret-pw" not in repr(full)
    assert load_settings({"DATABASE_URL": DB, "OPENROUTER_API_KEY": " "}).openrouter_api_key is None


def test_context_settings_defaults_and_ranges() -> None:
    s = load_settings({"DATABASE_URL": DB})
    assert (s.context_budget_chars, s.income_conflict_tolerance_pct, s.balance_max_age_hours) == (
        6000, 10.0, 24,
    )
    custom = load_settings({
        "DATABASE_URL": DB, "CONTEXT_BUDGET_CHARS": "500", "INCOME_CONFLICT_TOLERANCE_PCT": "100",
        "BALANCE_MAX_AGE_HOURS": "48",
    })
    assert (custom.context_budget_chars, custom.income_conflict_tolerance_pct) == (500, 100.0)
    assert custom.balance_max_age_hours == 48


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("CONTEXT_BUDGET_CHARS", "499"), ("CONTEXT_BUDGET_CHARS", "20001"),
        ("CONTEXT_BUDGET_CHARS", "x"), ("INCOME_CONFLICT_TOLERANCE_PCT", "0"),
        ("INCOME_CONFLICT_TOLERANCE_PCT", "101"), ("BALANCE_MAX_AGE_HOURS", "0"),
        ("LLM_TIMEOUT_S", "0"), ("LLM_TIMEOUT_S", "301"), ("LLM_MAX_RETRIES", "4"),
        ("LLM_BASE_URL", "ftp://x"),
    ],
)
def test_invalid_context_settings_raise(name: str, value: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings({"DATABASE_URL": DB, name: value})
    assert name in str(info.value)


def test_observability_flags_default_off() -> None:
    s = load_settings({"DATABASE_URL": DB})
    assert s.otel_enabled is False and s.langfuse_enabled is False
    assert s.otel_exporter_otlp_endpoint is None
    assert s.otel_service_name == "debt-renegotiation-copilot-api"
    assert s.langfuse_host == "https://cloud.langfuse.com"


@pytest.mark.parametrize(
    "env",
    [
        {"OTEL_ENABLED": "true"},
        {"OTEL_ENABLED": "true", "OTEL_EXPORTER_OTLP_ENDPOINT": "collector:4318"},
        {"OTEL_EXPORTER_OTLP_ENDPOINT": "ftp://x"},
        {"LANGFUSE_ENABLED": "true"},
        {"LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "pk"},
        {"LANGFUSE_ENABLED": "true", "LANGFUSE_SECRET_KEY": "sk"},
        {"LANGFUSE_HOST": "cloud.langfuse.com"},
        {"OTEL_ENABLED": "maybe"},
    ],
)
def test_enabled_adapter_requires_its_settings(env: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        load_settings({"DATABASE_URL": DB, **env})


def test_enabled_adapter_accepts_complete_settings() -> None:
    s = load_settings({
        "DATABASE_URL": DB, "OTEL_ENABLED": "true",
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://collector:4318", "LANGFUSE_ENABLED": "true",
        "LANGFUSE_PUBLIC_KEY": "pk-1", "LANGFUSE_SECRET_KEY": "sk-1",
    })
    assert s.otel_enabled and s.langfuse_enabled


def test_observability_secrets_not_in_repr() -> None:
    s = load_settings({
        "DATABASE_URL": DB, "LANGFUSE_ENABLED": "true",
        "LANGFUSE_PUBLIC_KEY": "pk-visible-test", "LANGFUSE_SECRET_KEY": "sk-secret-test",
    })
    text = repr(s)
    assert "sk-secret-test" not in text and "pk-visible-test" not in text
    with pytest.raises(ConfigError) as info:
        load_settings({"DATABASE_URL": DB, "LANGFUSE_ENABLED": "true", "LANGFUSE_PUBLIC_KEY": "pk-1"})
    assert "pk-1" not in str(info.value)


def test_http_settings_defaults_and_ranges() -> None:
    s = load_settings({"DATABASE_URL": DB})
    assert s.cors_allow_origins == ("http://localhost:5174",)
    assert s.debug_routes_enabled is True and s.rag_auto_ingest is True
    assert s.rag_docs_dir.replace("\\", "/").endswith("db/seed/docs")
    custom = load_settings({
        "DATABASE_URL": DB, "WEB_PORT": "5180", "DEBUG_ROUTES_ENABLED": "false",
        "RAG_AUTO_INGEST": "0", "RAG_DOCS_DIR": "/app/seed-docs",
    })
    assert custom.cors_allow_origins == ("http://localhost:5180",)
    assert (custom.debug_routes_enabled, custom.rag_auto_ingest) == (False, False)
    assert custom.rag_docs_dir == "/app/seed-docs"
    listed = load_settings({
        "DATABASE_URL": DB, "CORS_ALLOW_ORIGINS": "https://a.example, http://b.example:81/",
    })
    assert listed.cors_allow_origins == ("https://a.example", "http://b.example:81")


@pytest.mark.parametrize(
    "extra",
    [
        {"CORS_ALLOW_ORIGINS": "*"},
        {"CORS_ALLOW_ORIGINS": "localhost:5174"},
        {"CORS_ALLOW_ORIGINS": "http://a.example/path"},
        {"CORS_ALLOW_ORIGINS": " , "},
        {"WEB_PORT": "0"},
        {"DEBUG_ROUTES_ENABLED": "maybe"},
        {"RAG_AUTO_INGEST": "maybe"},
    ],
)
def test_invalid_http_settings_raise(extra: dict[str, str]) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings({"DATABASE_URL": DB, **extra})
    assert "secret-pw" not in str(info.value)
