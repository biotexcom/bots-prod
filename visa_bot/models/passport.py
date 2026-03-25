"""Passport model — represents a row in visa_bot.passports."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Passport(BaseModel):
    """Frozen Pydantic model for a passport record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    passport_number: str
    full_name: str
    valid_until: date
    is_current: bool = True
    file_id: str | None = None
    created_at: datetime
