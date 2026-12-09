"""Environment configuration, validated once at startup. Secrets are never logged."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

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
DEFAULT_WEB_PORT = 5174
DEFAULT_RAG_DOCS_DIR = str(Path(__file__).resolve().parents[2] / "db" / "seed" / "docs")


def _origins(env: Mapping[str, str]) -> tuple[str, ...]:
    """Comma-separated http(s) origins; the default is the web origin of `WEB_PORT`."""
    raw = env.get("CORS_ALLOW_ORIGINS", "").strip()
    if not raw:
        port = _integer(env, "WEB_PORT", DEFAULT_WEB_PORT, 1, 65535)
        return (f"http://localhost:{port}",)
    origins: list[str] = []
    for item in raw.split(","):
        origin = item.strip().rstrip("/")
        if not origin:
            continue
        rest = origin.split("://", 1)[1] if origin.startswith(("http://", "https://")) else ""
        if not rest or "/" in rest or rest == "*":
            raise ConfigError("CORS_ALLOW_ORIGINS must list http(s) origins without a path")
        origins.append(origin)
    if not origins:
        raise ConfigError("CORS_ALLOW_ORIGINS must list at least one origin")
    return tuple(origins)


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
    llm_provider: str = "openrouter"
    openrouter_api_key: str | None = None
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str | None = None
    llm_timeout_s: float = 60.0
    llm_max_retries: int = 1
    context_budget_chars: int = 6000
    income_conflict_tolerance_pct: float = 10.0
    balance_max_age_hours: int = 24
    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str | None = None
    otel_service_name: str = "debt-renegotiation-copilot-api"
    langfuse_enabled: bool = False
    langfuse_host: str = "https://cloud.langfuse.com"
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    cors_allow_origins: tuple[str, ...] = (f"http://localhost:{DEFAULT_WEB_PORT}",)
    debug_routes_enabled: bool = True
    rag_auto_ingest: bool = True
    rag_docs_dir: str = DEFAULT_RAG_DOCS_DIR

    def __repr__(self) -> str:  # never print the database URL or the LLM key
        return (
            f"Settings(mcp_server_url={self.mcp_server_url!r}, mcp_timeout_s={self.mcp_timeout_s}, "
            f"mcp_max_retries={self.mcp_max_retries}, db_timeout_s={self.db_timeout_s}, "
            f"log_payloads={self.log_payloads}, embedding_model={self.embedding_model!r}, "
            f"rag_top_k={self.rag_top_k}, llm_provider={self.llm_provider!r}, "
            f"llm_base_url={self.llm_base_url!r}, llm_model={self.llm_model!r}, "
            f"llm_timeout_s={self.llm_timeout_s}, llm_max_retries={self.llm_max_retries}, "
            f"context_budget_chars={self.context_budget_chars}, "
            f"income_conflict_tolerance_pct={self.income_conflict_tolerance_pct}, "
            f"balance_max_age_hours={self.balance_max_age_hours}, "
            f"otel_enabled={self.otel_enabled}, "
            f"otel_exporter_otlp_endpoint={self.otel_exporter_otlp_endpoint!r}, "
            f"otel_service_name={self.otel_service_name!r}, "
            f"langfuse_enabled={self.langfuse_enabled}, langfuse_host={self.langfuse_host!r}, "
            f"cors_allow_origins={self.cors_allow_origins!r}, "
            f"debug_routes_enabled={self.debug_routes_enabled}, "
            f"rag_auto_ingest={self.rag_auto_ingest}, rag_docs_dir={self.rag_docs_dir!r})"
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
    llm_base_url = source.get("LLM_BASE_URL", "").strip() or Settings.llm_base_url
    if not llm_base_url.startswith(("http://", "https://")):
        raise ConfigError("LLM_BASE_URL must be an http(s) URL")
    otel_enabled = _boolean(source, "OTEL_ENABLED", False)
    otel_endpoint = source.get("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip() or None
    if otel_enabled and not otel_endpoint:
        raise ConfigError("OTEL_EXPORTER_OTLP_ENDPOINT is required when OTEL_ENABLED=true")
    if otel_endpoint and not otel_endpoint.startswith(("http://", "https://")):
        raise ConfigError("OTEL_EXPORTER_OTLP_ENDPOINT must be an http(s) URL")
    langfuse_enabled = _boolean(source, "LANGFUSE_ENABLED", False)
    langfuse_host = source.get("LANGFUSE_HOST", "").strip() or Settings.langfuse_host
    if not langfuse_host.startswith(("http://", "https://")):
        raise ConfigError("LANGFUSE_HOST must be an http(s) URL")
    langfuse_public = source.get("LANGFUSE_PUBLIC_KEY", "").strip() or None
    langfuse_secret = source.get("LANGFUSE_SECRET_KEY", "").strip() or None
    if langfuse_enabled:
        for name, value in (
            ("LANGFUSE_PUBLIC_KEY", langfuse_public), ("LANGFUSE_SECRET_KEY", langfuse_secret)
        ):
            if not value:
                raise ConfigError(f"{name} is required when LANGFUSE_ENABLED=true")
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
        llm_provider=source.get("LLM_PROVIDER", "").strip() or Settings.llm_provider,
        openrouter_api_key=source.get("OPENROUTER_API_KEY", "").strip() or None,
        llm_base_url=llm_base_url,
        llm_model=source.get("LLM_MODEL", "").strip() or None,
        llm_timeout_s=_number(source, "LLM_TIMEOUT_S", 60.0, 0, 300),
        llm_max_retries=_integer(source, "LLM_MAX_RETRIES", 1, 0, 3),
        context_budget_chars=_integer(source, "CONTEXT_BUDGET_CHARS", 6000, 500, 20000),
        income_conflict_tolerance_pct=_number(
            source, "INCOME_CONFLICT_TOLERANCE_PCT", 10.0, 0, 100
        ),
        balance_max_age_hours=_integer(source, "BALANCE_MAX_AGE_HOURS", 24, 1, 8760),
        otel_enabled=otel_enabled,
        otel_exporter_otlp_endpoint=otel_endpoint,
        otel_service_name=source.get("OTEL_SERVICE_NAME", "").strip() or Settings.otel_service_name,
        langfuse_enabled=langfuse_enabled,
        langfuse_host=langfuse_host,
        langfuse_public_key=langfuse_public,
        langfuse_secret_key=langfuse_secret,
        cors_allow_origins=_origins(source),
        debug_routes_enabled=_boolean(source, "DEBUG_ROUTES_ENABLED", True),
        rag_auto_ingest=_boolean(source, "RAG_AUTO_INGEST", True),
        rag_docs_dir=source.get("RAG_DOCS_DIR", "").strip() or DEFAULT_RAG_DOCS_DIR,
    )
