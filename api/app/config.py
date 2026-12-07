"""Environment configuration, validated once at startup. Secrets are never logged."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from app.errors import ConfigError


def _number(env: Mapping[str, str], name: str, default: float, low: float, high: float) -> float:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc
    if not (low < value <= high):
        raise ConfigError(f"{name} must be greater than {low} and at most {high}")
    return value


def _integer(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if not (low <= value <= high):
        raise ConfigError(f"{name} must be between {low} and {high}")
    return value


def _boolean(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name, "").strip().lower()
    if not raw:
        return default
    if raw in ("true", "1", "yes"):
        return True
    if raw in ("false", "0", "no"):
        return False
    raise ConfigError(f"{name} must be true or false")


DEFAULT_EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


@dataclass(frozen=True)
class Settings:
    database_url: str
    mcp_server_url: str = "http://localhost:8081"
    mcp_timeout_s: float = 10.0
    mcp_max_retries: int = 2
    db_timeout_s: float = 5.0
    log_payloads: bool = False
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    embedding_cache_dir: str | None = None
    rag_top_k: int = 3

    def __repr__(self) -> str:  # never print the database URL (it holds a password)
        return (
            f"Settings(mcp_server_url={self.mcp_server_url!r}, mcp_timeout_s={self.mcp_timeout_s}, "
            f"mcp_max_retries={self.mcp_max_retries}, db_timeout_s={self.db_timeout_s}, "
            f"log_payloads={self.log_payloads}, embedding_model={self.embedding_model!r}, "
            f"rag_top_k={self.rag_top_k})"
        )

    @property
    def mcp_endpoint(self) -> str:
        return self.mcp_server_url.rstrip("/") + "/mcp"


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Read and validate the environment. Raises ConfigError naming the bad variables."""
    source = os.environ if env is None else env
    database_url = source.get("DATABASE_URL", "").strip()
    if not database_url:
        raise ConfigError("DATABASE_URL is required")
    if not database_url.startswith(("postgresql://", "postgres://")):
        raise ConfigError("DATABASE_URL must be a postgresql:// URL")
    mcp_server_url = source.get("MCP_SERVER_URL", "").strip() or Settings.mcp_server_url
    if not mcp_server_url.startswith(("http://", "https://")):
        raise ConfigError("MCP_SERVER_URL must be an http(s) URL")
    return Settings(
        database_url=database_url,
        mcp_server_url=mcp_server_url,
        mcp_timeout_s=_number(source, "MCP_TIMEOUT_S", 10.0, 0, 120),
        mcp_max_retries=_integer(source, "MCP_MAX_RETRIES", 2, 0, 5),
        db_timeout_s=_number(source, "DB_TIMEOUT_S", 5.0, 0, 60),
        log_payloads=_boolean(source, "LOG_PAYLOADS", False),
        embedding_model=source.get("EMBEDDING_MODEL", "").strip() or DEFAULT_EMBEDDING_MODEL,
        embedding_cache_dir=source.get("EMBEDDING_CACHE_DIR", "").strip() or None,
        rag_top_k=_integer(source, "RAG_TOP_K", 3, 1, 10),
    )
