"""«Has this terminal event already happened since her LAST entry?»

The four partial UNIQUE indexes on `candidate_events` said a girl finalises
once in her life. Reality contradicts them — she enters the pipeline, falls
through, is returned to the call queue, is called again and enters again — so
migration `potential/006` drops them (owner 2026-07-30).

Their real job was narrower: stopping a STALE BUTTON from writing the same
terminal event twice. That is what this guard keeps, and it can express what an
index cannot — the difference between a double-tap (refused) and a legitimate
second lap through the pipeline (allowed).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

import structlog

from apps.potential.errors import FinalizationRepeatError
from apps.potential.models.enums import EventType

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

logger = structlog.get_logger(__name__)


class _Finalizable(Protocol):
    """The two fields the guard reads off an event row."""

    @property
    def event_type(self) -> EventType | str: ...

    @property
    def created_at(self) -> datetime: ...


def ensure_no_terminal_since_last_entry(
    events: Sequence[_Finalizable],
    *,
    event_type: EventType,
    contact_id: int,
) -> None:
    """Refuse a terminal event that already happened AFTER her LAST entry.

    No `added_to_pipeline` at all ⇒ ANY prior row of this type counts, because
    there is no lap to separate them. Events may arrive in any order; the guard
    compares timestamps rather than trusting the sequence.
    """
    entries = [
        e.created_at
        for e in events
        if e.event_type == EventType.ADDED_TO_PIPELINE
    ]
    last_entry = max(entries) if entries else None
    repeated = [
        e
        for e in events
        if e.event_type == event_type
        and (last_entry is None or e.created_at >= last_entry)
    ]
    if not repeated:
        return
    logger.info(
        "finalization_repeat_refused",
        contact_id=contact_id,
        event_type=str(event_type),
        since_last_entry=len(repeated),
    )
    msg = f"contact_id={contact_id} already has {event_type} since its last entry"
    raise FinalizationRepeatError(msg)
