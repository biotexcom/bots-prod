"""Phase S14 §7.6 + Rule 3 — coke-cycle counter for header.

`compute_last_coke_cycle(events, today)` walks events in arrival order
(callers guarantee ascending `(created_at, id)`) and returns the most
recent coke cycle's `(day_number, 21)` — or `None` when no coke event
ever fired. Day-counting respects the cycle's start date and freezes at
the closure date for closed cycles.

Rule 3 — counter persists across closure: `❌ Прекратила day 17 of 21`
displays as `17/21` even after stop. A new `coke_course` event resets
to day 1 on its start date.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode
from potential.services.track_state.coke_counter import compute_last_coke_cycle


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    created_at: datetime,
) -> CandidateEvent:
    return CandidateEvent(
        id=event_id,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=created_at,
        created_by=42,
    )


def _coke_started(
    event_id: int,
    start_date: date,
    created_at: datetime,
) -> CandidateEvent:
    return _ev(
        event_id,
        EventType.ACTION_SCHEDULED,
        {"kind": "coke_course", "start_date": start_date.isoformat()},
        created_at,
    )


def _coke_finished(event_id: int, created_at: datetime) -> CandidateEvent:
    return _ev(
        event_id,
        EventType.ACTION_COMPLETED,
        {"reason_code": ReasonCode.COKE_COURSE_FINISHED.value},
        created_at,
    )


def _coke_stopped(event_id: int, created_at: datetime) -> CandidateEvent:
    return _ev(
        event_id,
        EventType.ACTION_CANCELLED,
        {
            "reason_code": ReasonCode.STOPPED_COKE.value,
            "short_ru": "побочки",
            "short_uz": "yon ta'sir",
            "full_ru": "...",
            "full_uz": "...",
        },
        created_at,
    )


_TS = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)


def test_no_coke_events_returns_none() -> None:
    assert compute_last_coke_cycle([], today=date(2026, 5, 7)) is None


def test_only_period_event_returns_none() -> None:
    # An ACTION_SCHEDULED period_waiting event is NOT a coke cycle.
    period_ev = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-15"},
        _TS,
    )
    assert compute_last_coke_cycle([period_ev], today=date(2026, 5, 7)) is None


def test_active_cycle_day_5_of_21() -> None:
    started = _coke_started(1, date(2026, 5, 1), _TS)
    out = compute_last_coke_cycle([started], today=date(2026, 5, 5))
    # 2026-05-05 is day 5 of the cycle (start_date is day 1).
    assert out == (5, 21)


def test_active_cycle_day_1_on_start_date() -> None:
    started = _coke_started(1, date(2026, 5, 1), _TS)
    out = compute_last_coke_cycle([started], today=date(2026, 5, 1))
    assert out == (1, 21)


def test_active_cycle_caps_at_21_after_overrun() -> None:
    started = _coke_started(1, date(2026, 4, 1), _TS)
    out = compute_last_coke_cycle([started], today=date(2026, 5, 7))
    # Trainee overran without closing — still display 21/21 (cap), never 36/21.
    assert out == (21, 21)


def test_finished_cycle_freezes_at_close_date() -> None:
    started = _coke_started(1, date(2026, 4, 11), _TS)
    finished_at = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)  # day 21
    finished = _coke_finished(2, finished_at)
    out = compute_last_coke_cycle([started, finished], today=date(2026, 5, 10))
    # Frozen at day-21 (close - start + 1 = 21).
    assert out == (21, 21)


def test_stopped_cycle_freezes_at_stop_date() -> None:
    started = _coke_started(1, date(2026, 5, 1), _TS)
    stop_at = datetime(2026, 5, 17, 12, 0, tzinfo=UTC)
    stopped = _coke_stopped(2, stop_at)
    out = compute_last_coke_cycle([started, stopped], today=date(2026, 5, 30))
    # Frozen at day 17 (stop date - start date + 1).
    assert out == (17, 21)


def test_new_cycle_after_close_resets_counter() -> None:
    started_old = _coke_started(1, date(2026, 4, 1), _TS)
    stopped = _coke_stopped(2, datetime(2026, 4, 17, 12, 0, tzinfo=UTC))
    started_new = _coke_started(
        3,
        date(2026, 5, 1),
        datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
    )
    out = compute_last_coke_cycle(
        [started_old, stopped, started_new],
        today=date(2026, 5, 5),
    )
    # New cycle, day 5.
    assert out == (5, 21)


def test_coke_extended_resets_counter() -> None:
    """COKE_EXTENDED event starts a new cycle — counter resets to day 1."""
    started = _coke_started(1, date(2026, 4, 20), _TS)
    finished = _coke_finished(2, datetime(2026, 5, 10, 12, 0, tzinfo=UTC))
    extended = _ev(
        3,
        EventType.COKE_EXTENDED,
        {"previous_event_id": 2, "start_date": "2026-05-12"},
        datetime(2026, 5, 12, 10, 0, tzinfo=UTC),
    )
    out = compute_last_coke_cycle(
        [started, finished, extended],
        today=date(2026, 5, 15),
    )
    assert out == (4, 21)


def test_coke_extended_during_active_resets_counter() -> None:
    """COKE_EXTENDED during an active cycle resets counter to new start_date."""
    started = _coke_started(1, date(2026, 4, 20), _TS)
    extended = _ev(
        2,
        EventType.COKE_EXTENDED,
        {"previous_event_id": 1, "start_date": "2026-05-11"},
        datetime(2026, 5, 11, 10, 0, tzinfo=UTC),
    )
    out = compute_last_coke_cycle(
        [started, extended],
        today=date(2026, 5, 14),
    )
    assert out == (4, 21)


def test_coke_close_reads_end_date_from_payload() -> None:
    """S28 Bug #5: coke_counter must read end_date from ACTION_COMPLETED payload."""
    events = [
        _coke_started(1, date(2026, 5, 14), _TS),
        _ev(
            30,
            EventType.ACTION_COMPLETED,
            {
                "reason_code": ReasonCode.COKE_COURSE_FINISHED.value,
                "end_date": "2026-06-02",
            },
            datetime(2026, 6, 5, 11, 0, tzinfo=UTC),
        ),
    ]
    result = compute_last_coke_cycle(events, today=date(2026, 6, 6))
    assert result is not None
    assert result[0] == 20
