"""ContactPhone model — represents a row in call_bot.contact_phones."""

from datetime import datetime

import structlog
from pydantic import BaseModel, ConfigDict

logger = structlog.get_logger(__name__)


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


def primary_phone(phones: list[ContactPhone]) -> str:
    """Get primary phone number. Falls back to first phone."""
    for p in phones:
        if p.is_primary:
            return p.phone
    if not phones:
        logger.error("primary_phone_empty_list")
        return ""
    return phones[0].phone
