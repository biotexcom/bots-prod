import os
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        frozen=True,
        env_file=BASE_DIR / ".env",
        case_sensitive=False,
        extra="ignore",
    )

    # App mode
    debug: bool = False

    # Telegram bot
    bot_token: str

    # Supabase
    supabase_url: str
    supabase_key: str

    # Owner group (topic for admin commands, optional in production)
    owner_group_id: int | None = None
    owner_thread_id: int | None = None

    # Redis (FSM storage + webhook results)
    redis_url: str = ""

    # Unitalk telephony API
    unitalk_api_url: str = ""
    unitalk_api_token: str = ""
    unitalk_webhook_secret: str = ""
    webhook_port: int = 8080

    # ngrok dev tunnel (auto-exposes webhook_port to internet)
    ngrok_auth_token: str | None = None
    ngrok_domain: str | None = None  # static domain from ngrok dashboard

    # Dev bootstrap (seed managers on startup)
    owner_telegram_id: int | None = None
    trainee_telegram_id: int | None = None

    # SIP line for outbound calls (one global line)
    sip_line: str | None = None

    # Error notifications (separate topic for errors)
    error_topic_id: int | None = None

    # OCR services (AWS Textract + Google Gemini)
    gemini_api_key: str = ""
    aws_textract_access_key_id: str = ""
    aws_textract_secret_access_key: str = ""
    aws_textract_region_name: str = "us-east-1"

    @model_validator(mode="after")
    def _check_prod_required(self) -> Self:
        if self.debug:
            return self
        required = {
            "redis_url": self.redis_url,
            "unitalk_api_token": self.unitalk_api_token,
            "unitalk_webhook_secret": self.unitalk_webhook_secret,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            msg = f"Required in production (debug=False): {', '.join(missing)}"
            raise ValueError(msg)
        return self


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton. Call get_settings.cache_clear() in tests."""
    if os.getenv("ENV") == "test":
        return Settings(_env_file=BASE_DIR / ".env.test")  # type: ignore[call-arg]
    return Settings()  # type: ignore[call-arg]
