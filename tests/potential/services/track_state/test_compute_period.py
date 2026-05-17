"""Tests for compute_period — period sub-track only."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.period_enums import PeriodKind
from potential.models.track_state import PeriodState
from potential.services.track_state.period import compute_period

NOW = date(2026, 5, 17)


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    when: datetime | None = None,
    contact_id: int = 1,
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": event_id,
            "contact_id": contact_id,
            "event_type": event_type.value,
            "payload": payload,
            "created_at": when or datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC),
            "created_by": 100,
        },
    )


def test_empty_events_returns_empty_state() -> None:
    state = compute_period([], now=NOW)
    assert state == PeriodState()
    assert state.kind == PeriodKind.EMPTY


def test_period_waiting_sets_waiting_state() -> None:
    ev = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-20"},
    )
    state = compute_period([ev], now=NOW)
    assert state.kind == PeriodKind.WAITING
    assert state.expected == date(2026, 5, 20)
    assert state.waiting_event_id == 1
    assert state.overdue_days == 0
    assert state.extension_count == 0


def test_period_waiting_overdue_computed_post_fold() -> None:
    ev = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-10"},
    )
    state = compute_period([ev], now=date(2026, 5, 17))
    assert state.kind == PeriodKind.WAITING
    assert state.overdue_days == 7


def test_period_not_yet_overdue_is_zero() -> None:
    ev = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-20"},
    )
    state = compute_period([ev], now=date(2026, 5, 17))
    assert state.overdue_days == 0


def test_period_started_sets_started_state() -> None:
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-10"},
    )
    e2 = _ev(
        2,
        EventType.ACTION_COMPLETED,
        {"reason_code": "period_started", "period_date": "2026-05-12"},
    )
    state = compute_period([e1, e2], now=NOW)
    assert state.kind == PeriodKind.STARTED
    assert state.period_date == date(2026, 5, 12)
    assert state.waiting_event_id is None


def test_period_started_uses_expected_when_no_period_date() -> None:
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-10"},
    )
    e2 = _ev(2, EventType.ACTION_COMPLETED, {"reason_code": "period_started"})
    state = compute_period([e1, e2], now=NOW)
    assert state.kind == PeriodKind.STARTED
    assert state.period_date == date(2026, 5, 10)


def test_period_cancelled_sets_cancelled_state() -> None:
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-10"},
    )
    e2 = _ev(
        2,
        EventType.ACTION_CANCELLED,
        {
            "reason_code": "period_cancelled",
            "cancel_date": "2026-05-11",
            "short_ru": "Отменили",
            "short_uz": "Bekor qilindi",
            "full_ru": "Полное описание",
            "full_uz": "To'liq tavsif",
        },
    )
    state = compute_period([e1, e2], now=NOW)
    assert state.kind == PeriodKind.CANCELLED
    assert state.closed_at == date(2026, 5, 11)
    assert state.closed_reason_code == "period_cancelled"
    assert state.closed_reason_ru == "Отменили"
    assert state.closed_reason_uz == "Bekor qilindi"
    assert state.full_ru == "Полное описание"
    assert state.full_uz == "To'liq tavsif"


def test_period_cancelled_uses_created_at_when_no_cancel_date() -> None:
    created = datetime(2026, 5, 9, 10, 0, 0, tzinfo=UTC)
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-10"},
    )
    e2 = _ev(
        2, EventType.ACTION_CANCELLED, {"reason_code": "period_cancelled"}, when=created
    )
    state = compute_period([e1, e2], now=NOW)
    assert state.kind == PeriodKind.CANCELLED
    assert state.closed_at == date(2026, 5, 9)


def test_coke_course_event_is_ignored() -> None:
    ev = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "coke_course", "start_date": "2026-05-01"},
    )
    state = compute_period([ev], now=NOW)
    assert state.kind == PeriodKind.EMPTY


def test_coke_extended_event_is_ignored() -> None:
    ev = _ev(
        1, EventType.COKE_EXTENDED, {"start_date": "2026-05-01", "full_ru": "text"}
    )
    state = compute_period([ev], now=NOW)
    assert state.kind == PeriodKind.EMPTY


def test_coke_completed_event_is_ignored() -> None:
    ev = _ev(
        1,
        EventType.ACTION_COMPLETED,
        {"reason_code": "coke_course_finished", "end_date": "2026-05-10"},
    )
    state = compute_period([ev], now=NOW)
    assert state.kind == PeriodKind.EMPTY


def test_extension_bumps_expected_and_count() -> None:
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-10"},
    )
    e2 = _ev(
        2,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 1,
            "new_expected_date": "2026-05-17",
            "full_ru": "Перенесли",
            "full_uz": "Kechiktirildi",
        },
    )
    state = compute_period([e1, e2], now=date(2026, 5, 14))
    assert state.kind == PeriodKind.WAITING
    assert state.expected == date(2026, 5, 17)
    assert state.extension_count == 1
    assert state.waiting_event_id == 1
    assert state.full_ru == "Перенесли"
    assert state.full_uz == "Kechiktirildi"


def test_extension_ignored_if_not_in_chain() -> None:
    """ACTION_EXTENDED referencing an unrelated event must be ignored."""
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-10"},
    )
    e2 = _ev(
        2,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 999, "new_expected_date": "2026-05-17"},
    )
    state = compute_period([e1, e2], now=NOW)
    assert state.kind == PeriodKind.WAITING
    assert state.expected == date(2026, 5, 10)
    assert state.extension_count == 0


def test_chained_extensions_tracked() -> None:
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-01"},
    )
    e2 = _ev(
        2,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 1, "new_expected_date": "2026-05-08"},
    )
    e3 = _ev(
        3,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 2, "new_expected_date": "2026-05-15"},
    )
    state = compute_period([e1, e2, e3], now=date(2026, 5, 16))
    assert state.extension_count == 2
    assert state.expected == date(2026, 5, 15)
    assert state.overdue_days == 1


def test_period_cancelled_without_waiting_is_ignored() -> None:
    ev = _ev(
        2,
        EventType.ACTION_CANCELLED,
        {"reason_code": "period_cancelled", "cancel_date": "2026-05-11"},
    )
    state = compute_period([ev], now=NOW)
    assert state.kind == PeriodKind.EMPTY


def test_period_started_without_waiting_is_ignored() -> None:
    ev = _ev(
        2,
        EventType.ACTION_COMPLETED,
        {"reason_code": "period_started", "period_date": "2026-05-12"},
    )
    state = compute_period([ev], now=NOW)
    assert state.kind == PeriodKind.EMPTY


def test_new_waiting_resets_after_started() -> None:
    e1 = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-01"},
    )
    e2 = _ev(
        2,
        EventType.ACTION_COMPLETED,
        {"reason_code": "period_started", "period_date": "2026-04-05"},
    )
    e3 = _ev(
        3,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-05-20"},
    )
    state = compute_period([e1, e2, e3], now=NOW)
    assert state.kind == PeriodKind.WAITING
    assert state.expected == date(2026, 5, 20)
    assert state.extension_count == 0
