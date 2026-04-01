"""Application settings — shared + per-domain nested config."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class CallBotConfig(BaseModel):
    """Call-bot domain settings (env prefix: CALL__)."""

    model_config = ConfigDict(frozen=True)

    # Topic (group thread for admin commands)
    topic_group_id: int | None = None
    topic_thread_id: int | None = None

    # Unitalk telephony API
    unitalk_api_url: str = ""
    unitalk_api_token: str = ""
    unitalk_webhook_secret: str = ""
    webhook_port: int = 8080

    # SIP line for outbound calls
    sip_line: str | None = None

    # ngrok dev tunnel
    ngrok_auth_token: str | None = None
    ngrok_domain: str | None = None


class VisaBotConfig(BaseModel):
    """Visa-bot domain settings (env prefix: VISA__)."""

    model_config = ConfigDict(frozen=True)

    topic_group_id: int | None = None
    topic_thread_id: int | None = None


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        frozen=True,
        env_file=BASE_DIR / ".env",
        env_nested_delimiter="__",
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

    # Redis (FSM storage + webhook results)
    redis_url: str = ""

    # Google Sheets (OAuth2) — shared by all bots
    google_oauth_credentials_path: str = ""
    google_authorized_user_path: str = ""
    sheets_manager_email: str = ""
    sheets_folder_id: str = ""

    # OCR services (AWS Textract + Google Gemini) — shared by all bots
    gemini_api_key: str = ""
    aws_textract_access_key_id: str = ""
    aws_textract_secret_access_key: str = ""
    aws_textract_region_name: str = ""

    # Shared test topic — fallback when domain-specific topic is not set
    # In prod each bot has its own topic (CALL__TOPIC_*, VISA__TOPIC_*)
    # In test both bots share one topic (TOPIC_GROUP_ID, TOPIC_THREAD_ID)
    topic_group_id: int | None = None
    topic_thread_id: int | None = None

    # Error topic for error alerts → Telegram
    error_topic_group_id: int = 0
    error_topic_id: int = 0

    # Call-bot domain config
    call: CallBotConfig = CallBotConfig()

    # Visa-bot domain config
    visa: VisaBotConfig = VisaBotConfig()

    @model_validator(mode="after")
    def _apply_shared_topic(self) -> Self:
        """Fall back to shared topic_group_id/topic_thread_id when domain-specific not set."""
        if self.topic_group_id is not None:
            if self.call.topic_group_id is None:
                object.__setattr__(
                    self.call, "topic_group_id", self.topic_group_id,
                )
                object.__setattr__(
                    self.call, "topic_thread_id", self.topic_thread_id,
                )
            if self.visa.topic_group_id is None:
                object.__setattr__(
                    self.visa, "topic_group_id", self.topic_group_id,
                )
                object.__setattr__(
                    self.visa, "topic_thread_id", self.topic_thread_id,
                )
        return self

    @model_validator(mode="after")
    def _check_prod_required(self) -> Self:
        if self.debug:
            return self
        required = {
            "redis_url": self.redis_url,
            "call.unitalk_api_token": self.call.unitalk_api_token,
            "call.unitalk_webhook_secret": self.call.unitalk_webhook_secret,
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
