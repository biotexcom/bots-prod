"""Extension model — represents a row in visa_bot.extensions."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import Country, ExtensionType


class Extension(BaseModel):
    """Frozen Pydantic model for a stay extension record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    passport_id: UUID
    country: Country
    type: ExtensionType
    end_date: date
    file_id: str | None = None
    created_at: datetime
