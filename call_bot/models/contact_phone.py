"""ContactPhone model — represents a row in call_bot.contact_phones."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ContactPhone(BaseModel):
    """Frozen Pydantic model for a contact phone record."""

    model_config = ConfigDict(frozen=True)

    id: int
    contact_id: int
    phone: str
    country_code: str = "UZ"
    is_primary: bool = False
    has_telegram: bool = False
    telegram_username: str | None = None
    has_whatsapp: bool = False
    created_at: datetime
