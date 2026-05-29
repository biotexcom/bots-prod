"""CandidateEvent — single row in call_bot.candidate_events."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from potential.models.enums import EventType


@dataclass(frozen=True, slots=True)
class CandidateEvent:
    """Immutable projection of one event row.

    Built at the repo boundary via the direct constructor with
    `EventType(r["event_type"])` coercion (asyncpg returns event_type as text).
    Internal-only record — no Pydantic validation/serialization is used.
    """

    id: int
    contact_id: int
    event_type: EventType
    payload: dict[str, Any]
    created_at: datetime
    created_by: int | None
