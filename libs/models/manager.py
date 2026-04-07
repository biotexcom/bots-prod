"""Manager model — represents a row in call_bot.managers."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from libs.models.enums import ManagerRole


class Manager(BaseModel):
    """Frozen Pydantic model for a manager record.

    Stored in call_bot schema (shared between bots for auth).
    """

    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    pseudonym: str
    real_name: str | None = None
    email: str | None = None
    email_password: str | None = None
    spreadsheet_id: str | None = None
    unitalk_login: str | None = None
    unitalk_password: str | None = None
    sip_line: str | None = None
    role: ManagerRole
    is_active: bool
    created_at: datetime
