"""Girl model — represents a row in visa_bot.girls."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import Country, FinishReason, GirlStatus


class Girl(BaseModel):
    """Frozen Pydantic model for a girl record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    first_name: str
    last_name: str
    patronymic: str | None = None
    date_of_birth: date
    status: GirlStatus = GirlStatus.ACTIVE
    current_country: Country
    finish_reason: FinishReason | None = None
    finished_at: date | None = None
    available_from: date | None = None
    can_return: bool | None = None
    no_return_reason: str | None = None
    created_at: datetime
