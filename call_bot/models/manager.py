"""Manager model -- represents a row in public.managers."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from call_bot.models.enums import ManagerRole


class Manager(BaseModel):
    """Frozen Pydantic model for a manager record.

    Stored in public schema (shared between bots).
    """

    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    name: str
    real_name: str | None = None
    role: ManagerRole
    is_active: bool
    sip_line: str | None = None
    created_at: datetime
