"""Contact model — represents a row in call_bot.contacts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from libs.models.enums import BloodType, City, ContactStatus, Disposition


class Contact(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str | None = None
    city: City | None = None
    age: int | None = None
    height: int | None = None
    weight: int | None = None
    children_count: int | None = None
    cesarean_count: int | None = None
    blood_type: BloodType | None = None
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
    has_uz_phone: bool = False
    program_type: str | None = None
    source: str | None = None
    ad_first_called_at: datetime | None = None
