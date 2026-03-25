"""Program model — represents a row in visa_bot.programs."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import ProgramStatus


class Program(BaseModel):
    """Frozen Pydantic model for a surrogacy program record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    program_number: int = 1
    pregnancy_days: int | None = None
    pregnancy_input_date: date | None = None
    birth_date: date | None = None
    status: ProgramStatus = ProgramStatus.ACTIVE
    finished_at: date | None = None
    created_at: datetime
