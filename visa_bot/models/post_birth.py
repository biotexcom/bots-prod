"""PostBirth models — visa_bot.post_birth_records + post_birth_phones."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PostBirthRecord(BaseModel):
    """Frozen Pydantic model for a post-birth record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    program_id: UUID
    birth_date: date
    cesarean: bool
    can_return: bool
    available_from: date | None = None
    no_return_reason: str | None = None
    created_at: datetime


class PostBirthPhone(BaseModel):
    """Frozen Pydantic model for a post-birth phone number."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    post_birth_id: UUID
    phone: str
    created_at: datetime
