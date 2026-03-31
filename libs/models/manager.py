"""Manager model -- represents a row in public.managers."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from libs.models.enums import ManagerRole


class Manager(BaseModel):
    """Frozen Pydantic model for a manager record.

    Stored in public schema (shared between bots).
    """

    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    name: str
    real_name: str | None = None
    email: str | None = None
    password: str | None = None
    sip_line: str | None = None
    role: ManagerRole
    is_active: bool
    created_at: datetime
    spreadsheet_id: str | None = None
