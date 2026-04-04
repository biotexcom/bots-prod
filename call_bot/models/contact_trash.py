"""ContactTrash model — represents a row in call_bot.contacts_trash."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from call_bot.models.enums import BloodType, City, TrashReason


class ContactTrash(BaseModel):
    """Frozen Pydantic model for a trashed contact record."""

    model_config = ConfigDict(frozen=True)

    id: int
    phone: str
    name: str | None = None
    city: City | None = None
    age: int | None = None
    height: int | None = None
    weight: int | None = None
    children_count: int | None = None
    cesarean_count: int | None = None
    blood_type: BloodType | None = None
    trash_reason: TrashReason
    trashed_at: datetime
    trashed_by: int | None = None
    last_call_status: str | None = None
