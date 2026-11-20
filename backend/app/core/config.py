"""
Application configuration via Pydantic Settings.
All values are loaded from environment variables / .env file.
"""

from __future__ import annotations

import sys
from enum import Enum
from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(str, Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────────────── #
    app_env: Environment = Environment.DEVELOPMENT
    app_name: str = "VerdictIQ"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # ── API ───────────────────────────────────────────────── #
    api_v1_prefix: str = "/api"
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1

    # ── CORS ──────────────────────────────────────────────────── #
    # Stored as a comma-separated string in .env; parsed into list here
    # In production, set CORS_ORIGINS to your Cloudflare Pages URL(s) and
    # Render backend URL, e.g.:
    #   https://lawassist.pages.dev,https://lawassist-app.pages.dev
    cors_origins_raw: str = Field(
        default=(
            "http://localhost:5173,"
            "http://localhost:4321,"
            "http://127.0.0.1:5173,"
            "http://127.0.0.1:4321"
        ),
        validation_alias=AliasChoices("cors_origins", "cors_origin", "CORS_ORIGINS", "CORS_ORIGIN"),
    )

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    # ── Trusted Hosts ──────────────────────────────────────────── #
    # In production, set ALLOWED_HOSTS to your Render service hostname, e.g.:
    #   lawassist-api.onrender.com
    # Comma-separated. Wildcards supported: *.onrender.com
    allowed_hosts_raw: str = Field(
        default="localhost,127.0.0.1,0.0.0.0",
        alias="ALLOWED_HOSTS",
        validation_alias="allowed_hosts",
    )

    @property
    def allowed_hosts(self) -> list[str]:
        return [h.strip() for h in self.allowed_hosts_raw.split(",") if h.strip()]

    # ── JWT ───────────────────────────────────────────────── #
    jwt_secret_key: str = Field(
        default="dev_secret_key_change_this_in_production_min32",
        min_length=32,
        validation_alias=AliasChoices("jwt_secret_key", "jwt_secret", "JWT_SECRET_KEY", "JWT_SECRET"),
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # ── Cookie ────────────────────────────────────────────── #
    cookie_name: str = "verdictiq_rt"  # HTTP-only refresh token cookie
    cookie_domain: str | None = None
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_path: str = "/"

    # ── Database ──────────────────────────────────────────── #
    database_url: str = Field(
        default_factory=lambda: (
            "sqlite+aiosqlite:///" + (
                "/tmp/verdictiq.db" if sys.platform != "win32" else "./verdictiq.db"  # noqa: S108
            )
        ),
        description="Async SQLAlchemy URL (asyncpg/sqlite)",
    )
    database_url_sync: str = Field(
        default_factory=lambda: (
            "sqlite:///" + (
                "/tmp/verdictiq.db" if sys.platform != "win32" else "./verdictiq.db"  # noqa: S108
            )
        ),
        description="Sync SQLAlchemy URL for Alembic",
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    db_echo: bool = False  # SQL logging — only in dev

    @model_validator(mode="after")
    def set_production_defaults(self) -> Settings:
        if self.app_env == Environment.DEVELOPMENT:
            object.__setattr__(self, "db_echo", self.debug)
        if self.app_env == Environment.PRODUCTION:
            object.__setattr__(self, "cookie_samesite", "none")
            object.__setattr__(self, "cookie_secure", True)
        return self

    # ── LLM providers (all OpenAI-compatible; Gemini intentionally removed) ── #
    # Comma-separated failover order. Providers without credentials are skipped.
    # Ollama (local CPU) is opt-in: add ",ollama" for offline development — it is far too slow
    # (≈1 min per answer on a laptop CPU) to be a silent fallback.
    llm_providers: str = Field(
        default="groq,openrouter,cerebras,openai",
        validation_alias=AliasChoices("llm_providers", "LLM_PROVIDERS"),
    )
    llm_timeout_seconds: int = 90
    llm_temperature: float = 0.1
    llm_max_tokens: int = 4096

    # Groq — model IDs verified against GET /openai/v1/models on 2026-11-18
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_models: str = "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b"

    # OpenRouter (free models are rate-limited; configure explicit model IDs)
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_models: str = "openrouter/free"

    # Cerebras
    cerebras_api_key: str = ""
    cerebras_base_url: str = "https://api.cerebras.ai/v1"
    cerebras_models: str = ""

    # Ollama (local development only; no key). Empty base URL disables it.
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_models: str = "qwen3.5:9b,qwen2.5:3b"

    # OpenAI (optional)
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_models: str = "gpt-4o-mini"

    # ── Case index (Qdrant Cloud; built offline by /indexer) ── #
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    case_index_collection: str = "sc_judgments_v1"
    # Dense (semantic) query embeddings in-process. Set CASE_INDEX_DENSE=false to run BM25-only on tiny instances.
    case_index_dense: bool = True
    # Where fastembed stores the ONNX models; render.yaml pre-downloads them here at build time.
    fastembed_cache_dir: str = ".fastembed_cache"
    # Supreme Court catalogue (every reported judgment since 1950, from AWS Open Data / eSCR metadata),
    # built by backend/scripts/build_sc_catalogue.py in the same Qdrant cluster.
    case_catalogue_collection: str = "sc_catalogue_v1"

    # ── Indian Kanoon ─────────────────────────────────────── #
    indian_kanoon_api_key: str = Field(default="placeholder_key", min_length=1)
    indian_kanoon_base_url: str = "https://api.indiankanoon.org"
    indian_kanoon_rate_limit_per_minute: int = 30
    indian_kanoon_max_results: int = 20
    # Spending guard (₹ per UTC day, at the API's published per-request prices). When reached, Kanoon calls
    # stop for the day with an honest "limit reached" error instead of running up the account.
    indian_kanoon_daily_budget_inr: float = 250.0

    # ── Cloudflare Workers AI (workers/verdictiq-ai) ────────────────── #
    # Reranking, embeddings and a fallback language model. The key defaults to a value derived from the Qdrant
    # API key (same derivation as the Worker's VQ_KEY secret); set CF_AI_WORKER_KEY to override.
    cf_ai_worker_url: str = "https://verdictiq-ai.parthashankar21.workers.dev"
    cf_ai_worker_key: str = ""

    # ── Cloudflare R2 ─────────────────────────────────────────── #
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = "lawassist"
    # Public URL for presigned URLs — leave empty to use endpoint_url
    r2_public_url: str = ""

    @property
    def r2_endpoint_url(self) -> str:
        return f"https://{self.r2_account_id}.r2.cloudflarestorage.com"

    # ── Rate Limiting ─────────────────────────────────────────── #
    rate_limit_default: str = "60/minute"     # Global default (all routes)
    rate_limit_auth: str = "5/minute"          # Login / register brute-force guard
    rate_limit_research: str = "10/minute"    # LLM pipeline abuse prevention
    rate_limit_analytics: str = "30/minute"   # Analytics polling

    # ── Upload Limits ─────────────────────────────────────────── #
    max_upload_size_bytes: int = 20 * 1024 * 1024   # 20 MB
    allowed_upload_mime_types: str = "application/pdf"

    # ── Subscription Plans (credits per plan) ─────────────── #
    plan_free_credits: int = 100
    plan_pro_credits: int = 150
    plan_max_credits: int = 800
    plan_enterprise_credits: int = 9999

    # ── Shared public demo account (credentials are shown on the sign-in page) ── #
    demo_account_enabled: bool = True
    demo_account_email: str = "demo@verdictiq.app"
    demo_account_password: str = "VerdictIQ-Demo-2026"
    demo_daily_research_limit: int = 30

    # ── Computed properties ───────────────────────────────── #
    @property
    def is_development(self) -> bool:
        return self.app_env == Environment.DEVELOPMENT

    @property
    def is_production(self) -> bool:
        return self.app_env == Environment.PRODUCTION

    @property
    def access_token_expire_seconds(self) -> int:
        return self.access_token_expire_minutes * 60

    @property
    def refresh_token_expire_seconds(self) -> int:
        return self.refresh_token_expire_days * 24 * 60 * 60

    def plan_credits(self, plan: str) -> int:
        """Return the credit allowance for a given plan name."""
        mapping = {
            "free": 100,
            "trial": 100,
            "pro": self.plan_pro_credits,
            "max": self.plan_max_credits,
            "enterprise": self.plan_enterprise_credits,
        }
        return mapping.get(plan, 100)


@lru_cache
def get_settings() -> Settings:
    """
    Return a cached Settings instance.
    Use FastAPI's Depends(get_settings) to inject into endpoints.
    """
    return Settings()


# Module-level convenience — use `settings.x` anywhere in the app
settings: Settings = get_settings()
