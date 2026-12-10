from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.database_url import normalize_database_url

# repo root: backend/app/config.py -> ../../
ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env.local"


class Settings(BaseSettings):
    """Loads the shared root .env.local used by both backend and frontend."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Veltrix Appliances Analyst"
    app_env: str = "local"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_fallback_model: str = "openrouter/free"
    embedding_model: str = "nvidia/nemotron-3.5-embed-1b:free"
    embedding_dim: int = 2048

    data_dir: str = "./data"
    reports_dir: str = "./reports"

    # --- S3-compatible object storage (Cloudflare R2 / MinIO / AWS) ---
    aws_endpoint_url_s3: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "auto"
    s3_bucket_name: str = "veltrix-dev"

    # --- Database ---
    # Plain postgresql:// (Neon paste) is auto-normalized to postgresql+asyncpg://
    database_url: str = (
        "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/veltrix"
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_database_url(value)
        return value

    # --- JWT / session auth ---
    jwt_secret_key: str = "change-me-in-local-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    refresh_cookie_name: str = "refresh_token"
    refresh_cookie_secure: bool = False
    refresh_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    refresh_cookie_path: str = "/api/v1/auth"

    # --- Bootstrap admin (seed script only) ---
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_full_name: str = "Bootstrap Admin"

    # --- Security ---
    trusted_hosts: str = "localhost,127.0.0.1"
    security_enable_hsts: bool = False
    security_hsts_max_age: int = 31_536_000
    enable_api_docs: bool = True
    max_request_body_bytes: int = 10 * 1024 * 1024

    # --- Rate limiting (slowapi) ---
    rate_limit_storage_uri: str = "memory://"
    rate_limit_default: str = "100/minute"
    rate_limit_health: str = "30/minute"
    rate_limit_chat: str = "10/minute"
    rate_limit_upload: str = "5/minute"
    rate_limit_report: str = "5/minute"
    rate_limit_auth: str = "20/minute"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"prod", "production"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def trusted_host_list(self) -> list[str]:
        return [h.strip() for h in self.trusted_hosts.split(",") if h.strip()]

    @property
    def refresh_cookie_secure_effective(self) -> bool:
        if self.is_production:
            return True
        return self.refresh_cookie_secure


@lru_cache
def get_settings() -> Settings:
    return Settings()
