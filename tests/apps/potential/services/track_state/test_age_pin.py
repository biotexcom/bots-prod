"""F2-65 §7: the program age is pinned at process entry (owner 2026-07-23).

Every fixture below is chosen so the assertion FAILS if the pin is ignored — a
birthday that crosses a real threshold, not one that merely passes.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.program_age_block import compute_program_age_block
from apps.potential.services.track_state.age_pin import compute_age_pin

# Turns 32 on 2026-07-25 — 31 (donor-eligible) on the 20th, 32 (blocked) after.
_DOB = date(1994, 7, 25)
_ENTRY = datetime(2026, 7, 20, tzinfo=UTC)
_TODAY = date(2026, 7, 27)


def _event(ev_id: int, event_type: EventType, when: datetime) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=1,
        event_type=event_type,
        payload={},
        created_at=when,
        created_by=None,
    )


def _sent_to_lab(ev_id: int, when: datetime) -> CandidateEvent:
    return _event(ev_id, EventType.SENT_TO_LAB, when)


def test_pin_freezes_the_age_of_the_entry_day() -> None:
    pin = compute_age_pin([_sent_to_lab(10, _ENTRY)], dob=_DOB)
    assert pin.age == 31  # she was 31 on 20 July
    assert pin.pinned_on == date(2026, 7, 20)
    assert pin.anchor_event_id == 10


def test_birthday_mid_process_does_not_close_the_donor_door() -> None:
    """The headline: 32 today, 31 at entry — the door stays open."""
    pin = compute_age_pin([_sent_to_lab(10, _ENTRY)], dob=_DOB)
    block = compute_program_age_block(
        dob=_DOB,
        anketa_age=None,
        effective_program="donor",
        donor_rejected=False,
        today=_TODAY,
        pin=pin,
    )
    assert block.age == 31
    assert block.donor_blocked_by is None


def test_without_the_pin_the_same_girl_loses_the_donor_door() -> None:
    """The inverse — proves the assertion above is about the PIN, not the dates."""
    block = compute_program_age_block(
        dob=_DOB,
        anketa_age=None,
        effective_program="donor",
        donor_rejected=False,
        today=_TODAY,
    )
    assert block.age == 32
    assert block.donor_blocked_by == "age"


def test_no_pin_before_entry_keeps_the_daily_recompute() -> None:
    pin = compute_age_pin([], dob=_DOB)
    assert pin.age is None
    block = compute_program_age_block(
        dob=_DOB,
        anketa_age=None,
        effective_program="donor",
        donor_rejected=False,
        today=_TODAY,
        pin=pin,
    )
    assert block.age == 32  # not entered → today's age, as before
    assert block.donor_blocked_by == "age"


def test_re_entry_re_pins_from_the_new_cycle() -> None:
    """§7: a new `added_to_pipeline` drops the old anchor; the new send re-pins."""
    events = [
        _sent_to_lab(10, _ENTRY),
        _event(11, EventType.ADDED_TO_PIPELINE, datetime(2027, 1, 1, tzinfo=UTC)),
        _sent_to_lab(12, datetime(2027, 2, 1, tzinfo=UTC)),
    ]
    pin = compute_age_pin(events, dob=_DOB)
    assert pin.anchor_event_id == 12
    assert pin.age == 32
    assert pin.pinned_on == date(2027, 2, 1)


def test_a_new_cycle_without_a_send_has_no_pin() -> None:
    """Re-entered but not yet sent to the lab → back to the daily recompute."""
    events = [
        _sent_to_lab(10, _ENTRY),
        _event(11, EventType.ADDED_TO_PIPELINE, datetime(2027, 1, 1, tzinfo=UTC)),
    ]
    assert compute_age_pin(events, dob=_DOB).age is None


def test_passport_over_limit_mid_process_stops_despite_the_pin() -> None:
    """The belt (owner 2026-07-27): a pin shields birthdays, never a discovered
    truth. A passport revealing 46 re-pins 46 AT ENTRY, so the stop is immediate."""
    passport_dob = date(1980, 1, 1)
    pin = compute_age_pin([_sent_to_lab(10, _ENTRY)], dob=passport_dob)
    block = compute_program_age_block(
        dob=passport_dob,
        anketa_age=29,
        effective_program="surrogate",
        donor_rejected=False,
        today=_TODAY,
        pin=pin,
    )
    assert block.full_stop is True


def test_the_pin_reads_her_local_entry_day_not_the_utc_one() -> None:
    """A 21:30 UTC send is already the next day in Tashkent (timezone.md §1)."""
    late = datetime(2026, 7, 24, 21, 30, tzinfo=UTC)  # 2026-07-25 02:30 in UZ
    pin = compute_age_pin([_sent_to_lab(10, late)], dob=_DOB)
    assert pin.pinned_on == date(2026, 7, 25)
    assert pin.age == 32  # her birthday, by HER clock
