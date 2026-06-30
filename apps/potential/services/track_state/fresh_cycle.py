"""compute_is_fresh_cycle -- is the contact in a fresh cycle (Bug 10)?

A contact is "fresh" if the most recent added_to_pipeline event is NOT
followed by any track action event.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType

_LIFECYCLE_TYPES: Final[frozenset[EventType]] = frozenset(
    {
        EventType.ADDED_TO_PIPELINE,
        EventType.CONTACT_RETURNED_TO_QUEUE,
        EventType.CONTACT_ARCHIVED,
        EventType.CONTACT_JOINED_PROGRAM,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
        EventType.CONTACT_REJECTED,
        # Administrative hand-off, not a track action: a reassigned-but-unworked
        # contact stays in its fresh cycle for the receiving manager.
        EventType.CONTACT_REASSIGNED,
    }
)


def compute_is_fresh_cycle(events: Iterable[CandidateEvent]) -> bool:
    is_fresh = False
    for ev in events:
        if ev.event_type == EventType.ADDED_TO_PIPELINE:
            is_fresh = True
        elif ev.event_type not in _LIFECYCLE_TYPES:
            is_fresh = False
    return is_fresh
