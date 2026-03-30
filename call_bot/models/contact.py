"""Contact model -- represents a row in call_bot.contacts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from call_bot.models.enums import CesareanCount, ContactStatus, Disposition


class Contact(BaseModel):
    """Frozen Pydantic model for a contact record.

    All optional fields default to None -- filled when data is available.
    Timestamps are auto-managed by the database.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    phone: str
    name: str | None = None
    city: str | None = None
    age: int | None = None
    height: int | None = None
    weight: int | None = None
    children_count: int | None = None
    cesarean_count: CesareanCount | None = None
    blood_type: str | None = None
    source: str | None = None
    status: ContactStatus = ContactStatus.NEW
    assigned_to: int | None = None
    assigned_at: datetime | None = None
    last_call_status: str | None = None
    created_at: datetime
    updated_at: datetime
    disposition: Disposition | None = None
    disposition_at: datetime | None = None
    disposition_by: int | None = None
    noanswer_streak: int = 0
