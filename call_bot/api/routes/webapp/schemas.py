"""API schemas for webapp endpoints."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class TelegramUser(BaseModel):
    """Telegram user from initData."""

    model_config = ConfigDict(frozen=True)

    id: int
    first_name: str = ""
    last_name: str | None = None
    username: str | None = None
    language_code: str | None = None
