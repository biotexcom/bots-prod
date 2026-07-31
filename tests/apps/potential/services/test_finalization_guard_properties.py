"""Property tests for the domain guard that replaced the one-per-life indexes.

For ANY shuffle of entry and terminal events the guard must refuse exactly
when a terminal event of the asked type sits at-or-after the LAST entry —
and, with no entry at all, when any prior row of that type exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from apps.potential.errors import FinalizationRepeatError
from apps.potential.models.enums import EventType
from apps.potential.services.finalization_guard import (
    ensure_no_terminal_since_last_entry,
)

BASE = datetime(2026, 7, 1, tzinfo=UTC)
TERMINAL = EventType.CONTACT_RETURNED_TO_QUEUE
OTHER = EventType.CONTACT_ARCHIVED


@dataclass(frozen=True, slots=True)
class _Ev:
    event_type: EventType
    created_at: datetime


_event_types = st.sampled_from([EventType.ADDED_TO_PIPELINE, TERMINAL, OTHER])
_offsets = st.integers(min_value=0, max_value=10_000)


@st.composite
def _histories(draw: st.DrawFn) -> list[_Ev]:
    pairs = draw(
        st.lists(st.tuples(_event_types, _offsets), min_size=0, max_size=12)
    )
    events = [_Ev(t, BASE + timedelta(minutes=m)) for t, m in pairs]
    return draw(st.permutations(events))


@given(events=_histories())
@settings(max_examples=200)
def test_refusal_matches_the_timestamp_rule_for_any_order(
    events: list[_Ev],
) -> None:
    entries = [
        e.created_at for e in events if e.event_type == EventType.ADDED_TO_PIPELINE
    ]
    last_entry = max(entries) if entries else None
    should_refuse = any(
        e.event_type == TERMINAL
        and (last_entry is None or e.created_at >= last_entry)
        for e in events
    )

    if should_refuse:
        with pytest.raises(FinalizationRepeatError):
            ensure_no_terminal_since_last_entry(
                events, event_type=TERMINAL, contact_id=1
            )
    else:
        ensure_no_terminal_since_last_entry(events, event_type=TERMINAL, contact_id=1)


@given(events=_histories())
@settings(max_examples=100)
def test_a_terminal_of_another_type_never_refuses_this_one(
    events: list[_Ev],
) -> None:
    """The guard is per-event-type: an archive never blocks a return."""
    stripped = [e for e in events if e.event_type != TERMINAL]
    ensure_no_terminal_since_last_entry(stripped, event_type=TERMINAL, contact_id=1)


def test_a_terminal_before_the_last_entry_is_a_legitimate_second_lap() -> None:
    events = [
        _Ev(TERMINAL, BASE),
        _Ev(EventType.ADDED_TO_PIPELINE, BASE + timedelta(days=1)),
    ]
    ensure_no_terminal_since_last_entry(events, event_type=TERMINAL, contact_id=1)


def test_no_entry_at_all_means_any_prior_terminal_refuses() -> None:
    events = [_Ev(TERMINAL, BASE)]
    with pytest.raises(FinalizationRepeatError):
        ensure_no_terminal_since_last_entry(events, event_type=TERMINAL, contact_id=1)


def test_a_terminal_sharing_the_entry_instant_refuses() -> None:
    """Equal timestamps (one transaction — `now()` is txn-stable) refuse.

    A terminal event co-written with the entry is a defect, never a lap, so
    the boundary is `>=`, not `>` — pinned here as a decision, not an accident.
    """
    events = [
        _Ev(EventType.ADDED_TO_PIPELINE, BASE),
        _Ev(TERMINAL, BASE),
    ]
    with pytest.raises(FinalizationRepeatError):
        ensure_no_terminal_since_last_entry(events, event_type=TERMINAL, contact_id=1)
