"""The domain check that replaced the four «one decision per life» indexes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from apps.potential.errors import FinalizationRepeatError
from apps.potential.models.enums import EventType
from apps.potential.services.finalization_guard import (
    ensure_no_terminal_since_last_entry,
)

CONTACT = 3446  # Zamira — the first girl production would have hit the wall with
_T0 = datetime(2026, 4, 3, 9, 0, tzinfo=UTC)


class _Event:
    """The two fields the guard reads — the real CandidateEvent has many more."""

    def __init__(self, event_type: EventType, minutes: int) -> None:
        self.event_type = event_type
        self.created_at = _T0 + timedelta(minutes=minutes)


def _entered(minutes: int) -> _Event:
    return _Event(EventType.ADDED_TO_PIPELINE, minutes)


def _returned(minutes: int) -> _Event:
    return _Event(EventType.CONTACT_RETURNED_TO_QUEUE, minutes)


def _guard(
    *events: _Event,
    event_type: EventType = EventType.CONTACT_RETURNED_TO_QUEUE,
) -> None:
    ensure_no_terminal_since_last_entry(
        list(events), event_type=event_type, contact_id=CONTACT
    )


def test_a_second_lap_through_the_pipeline_is_allowed() -> None:
    # Zamira's real shape: entered, returned, entered again — the second return
    # is legitimate and the unique index refused it.
    _guard(_entered(0), _returned(10), _entered(20))


def test_a_stale_double_tap_is_refused() -> None:
    with pytest.raises(FinalizationRepeatError):
        _guard(_entered(0), _returned(10), _returned(11))


def test_a_terminal_row_without_any_entry_is_refused() -> None:
    with pytest.raises(FinalizationRepeatError):
        _guard(_returned(10))


def test_a_different_terminal_event_does_not_block() -> None:
    _guard(
        _entered(0),
        _Event(EventType.CONTACT_ARCHIVED, 10),
        event_type=EventType.CONTACT_RETURNED_TO_QUEUE,
    )


def test_a_first_finalization_is_allowed() -> None:
    _guard(_entered(0))


def test_the_guard_reads_the_LAST_entry_not_the_first() -> None:
    # entered · returned · entered · returned · entered → the fifth event is the
    # last entry, so nothing terminal has happened since it.
    _guard(_entered(0), _returned(10), _entered(20), _returned(30), _entered(40))
