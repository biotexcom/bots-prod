"""Stay model — represents a row in visa_bot.stays."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import Country, StaySource


class Stay(BaseModel):
    """Frozen Pydantic model for a stay record (entry/exit)."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    passport_id: UUID
    country: Country
    entry_date: date
    exit_date: date | None = None
    source: StaySource = StaySource.MANUAL
    file_id: str | None = None
    created_at: datetime
