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

    # Chat / completions — Groq (https://console.groq.com/docs/overview)
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-20b"

    # Embeddings — OpenRouter free models
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    embedding_model: str = "nvidia/nemotron-3-embed-1b:free"

    data_dir: str = "./data"
    reports_dir: str = "./reports"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
