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
