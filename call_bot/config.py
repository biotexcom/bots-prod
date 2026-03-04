import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

IS_TEST_MODE = os.getenv("ENV") == "test"

_ENV_FILE = BASE_DIR / (".env.test" if IS_TEST_MODE else ".env")


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        frozen=True,
        env_file=_ENV_FILE,
        case_sensitive=False,
        extra="ignore",
    )

    bot_token: str
    supabase_url: str
    supabase_key: str
    owner_group_id: int
    owner_thread_id: int
    bot_lang: str = "ru"
    debug: bool = False
    redis_url: str = "redis://localhost:6379/0"
    unitalk_api_url: str = "https://api.unitalk.cloud/api"
    unitalk_api_token: str = ""
    unitalk_webhook_secret: str = ""
    webhook_port: int = 8080
    owner_telegram_id: int | None = None
    trainee_telegram_id: int | None = None
    trainee_sip_line: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton. Call get_settings.cache_clear() in tests."""
    return Settings()  # type: ignore[call-arg]
