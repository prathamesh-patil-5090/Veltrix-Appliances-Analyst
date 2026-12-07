from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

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
    groq_model: str = "openai/gpt-oss-20b"

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    embedding_model: str = "nvidia/nemotron-3-embed-1b:free"

    data_dir: str = "./data"
    reports_dir: str = "./reports"

    # --- Security ---
    trusted_hosts: str = "localhost,127.0.0.1"     # TrustedHostMiddleware (comma-separated). Empty = skip middleware (local only).
    security_enable_hsts: bool = False     # HSTS is off in local HTTP; enable in production behind HTTPS.
    security_hsts_max_age: int = 31_536_000     # HSTS max age (seconds)
    enable_api_docs: bool = True     # Hide /docs and /redoc outside local/dev.
    max_request_body_bytes: int = 10 * 1024 * 1024     # Max request body size (bytes) — mitigates oversized upload DoS.


    # --- Rate limiting (slowapi) ---
    rate_limit_storage_uri: str = "memory://"     # memory:// = in-process (dev). Production: redis://localhost:6379 or memcached://...
    rate_limit_default: str = "100/minute"
    rate_limit_health: str = "30/minute"
    rate_limit_chat: str = "10/minute"
    rate_limit_upload: str = "5/minute"
    rate_limit_report: str = "5/minute"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"prod", "production"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def trusted_host_list(self) -> list[str]:
        return [h.strip() for h in self.trusted_hosts.split(",") if h.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
