"""CandidateEvent — single row in call_bot.candidate_events."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from potential.models.enums import EventType


class CandidateEvent(BaseModel):
    """Immutable projection of one event row.

    asyncpg Record → `model_validate(dict(row))`.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    contact_id: int
    event_type: EventType
    payload: dict[str, Any]
    created_at: datetime
    created_by: int | None
