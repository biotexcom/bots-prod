"""CandidateEvent — single row in call_bot.candidate_events."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from apps.potential.models.enums import EventType


@dataclass(frozen=True, slots=True)
class CandidateEvent:
    """Shallow-immutable projection of one event row.

    `frozen=True` blocks attribute rebinding; the `payload` dict it holds is a
    live reference and is NOT deep-frozen — treat its contents as read-only
    (all readers use `.get(...)`; the same event lists are folded multiple
    times per `fetch_page`, so an in-place mutation would leak across passes).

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
