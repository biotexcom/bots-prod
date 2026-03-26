"""Blacklist model — represents a row in visa_bot.blacklist."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Blacklist(BaseModel):
    """Frozen Pydantic model for a blacklist record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    reason: str
    removed_at: date | None = None
    remove_reason: str | None = None
    created_at: datetime
