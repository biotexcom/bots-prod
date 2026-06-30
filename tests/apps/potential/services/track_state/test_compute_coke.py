"""Tests for compute_coke (S26 per-stage split)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.period_enums import CokeKind
from apps.potential.models.track_state import CokeState
from apps.potential.services.track_state.period import compute_coke


def _ev(
    id_: int, event_type: EventType, payload: dict[str, object], days_offset: int = 0
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 5, 1 + days_offset, tzinfo=UTC),
        created_by=42,
    )


class TestComputeCoke:
    def test_empty_events(self) -> None:
        result = compute_coke([], now=date(2026, 5, 17))
        assert result == CokeState()
        assert result.kind == CokeKind.EMPTY

    def test_coke_active(self) -> None:
        ev = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-01"},
        )
        result = compute_coke([ev], now=date(2026, 5, 17))
        assert result.kind == CokeKind.ACTIVE
        assert result.coke_start == date(2026, 5, 1)
        assert result.coke_day == 17

    def test_coke_finished(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_COMPLETED,
                {"reason_code": "coke_course_finished", "end_date": "2026-05-21"},
                days_offset=20,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 22))
        assert result.kind == CokeKind.FINISHED
        assert result.coke_total_days == 21
        # closed_auto_trigger is captured only on a STOPPED stage; a naturally
        # FINISHED course leaves it at the model default None.
        assert result.closed_auto_trigger is None

    def test_coke_stopped(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-07",
                    "full_ru": "горькие",
                    "full_uz": "achchiq",
                },
                days_offset=6,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.STOPPED
        assert result.coke_total_days == 7
        assert result.closed_reason_ru == "горькие"
        assert result.closed_reason_uz == "achchiq"

    def test_coke_stopped_dif_trigger_is_captured(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-10",
                    "previous_event_id": 1,
                    "auto_trigger": "dif_injected",
                },
                days_offset=9,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.STOPPED
        assert result.closed_auto_trigger == "dif_injected"

    def test_coke_stopped_manual_has_no_trigger(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-10",
                    "previous_event_id": 1,
                    "full_ru": "Перестала",
                    "full_uz": "Toxtatdi",
                },
                days_offset=9,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.STOPPED
        assert result.closed_auto_trigger is None

    def test_period_events_ignored(self) -> None:
        ev = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
        )
        result = compute_coke([ev], now=date(2026, 5, 17))
        assert result == CokeState()

    def test_coke_extended(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.COKE_EXTENDED,
                {
                    "start_date": "2026-05-01",
                    "full_ru": "продлено",
                    "full_uz": "uzaytirildi",
                },
                days_offset=21,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 25))
        assert result.kind == CokeKind.ACTIVE
        assert result.extension_count == 1
        assert result.full_ru == "продлено"
        assert result.full_uz == "uzaytirildi"

    def test_coke_day_min_is_1(self) -> None:
        """coke_day floors at 1 on AND before the start date.

        A coke course may be scheduled to start in the future (the start
        picker accepts any calendar date). Viewed before it starts, the
        elapsed-day count is <= 0 and MUST display as day 1, never 0 or
        negative.
        """
        ev = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-17"},
        )
        # On the start date: elapsed day == 1.
        on_start = compute_coke([ev], now=date(2026, 5, 17))
        assert on_start.kind == CokeKind.ACTIVE
        assert on_start.coke_day == 1
        # Before the start date (future-dated course): raw day <= 0 -> floor 1.
        before_start = compute_coke([ev], now=date(2026, 5, 10))
        assert before_start.kind == CokeKind.ACTIVE
        assert before_start.coke_day == 1

    def test_coke_finished_uses_created_at_when_no_end_date(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_COMPLETED,
                {"reason_code": "coke_course_finished"},
                days_offset=9,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.FINISHED
        assert result.closed_at == date(2026, 5, 10)
        assert result.coke_total_days == 10  # May 1 to May 10 inclusive

    def test_coke_stopped_uses_created_at_when_no_stop_date(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {"reason_code": "stopped_coke"},
                days_offset=4,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.STOPPED
        assert result.closed_at == date(2026, 5, 5)
        assert result.coke_total_days == 5

    def test_completed_without_active_coke_is_ignored(self) -> None:
        ev = _ev(
            1,
            EventType.ACTION_COMPLETED,
            {"reason_code": "coke_course_finished", "end_date": "2026-05-10"},
        )
        result = compute_coke([ev], now=date(2026, 5, 17))
        assert result.kind == CokeKind.EMPTY

    def test_cancelled_without_active_coke_is_ignored(self) -> None:
        ev = _ev(
            1,
            EventType.ACTION_CANCELLED,
            {"reason_code": "stopped_coke", "stop_date": "2026-05-10"},
        )
        result = compute_coke([ev], now=date(2026, 5, 17))
        assert result.kind == CokeKind.EMPTY

    def test_new_coke_resets_after_finished(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-04-01"},
            ),
            _ev(
                2,
                EventType.ACTION_COMPLETED,
                {"reason_code": "coke_course_finished", "end_date": "2026-04-21"},
                days_offset=20,
            ),
            _ev(
                3,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
                days_offset=30,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.ACTIVE
        assert result.coke_start == date(2026, 5, 1)
        assert result.extension_count == 0

    def test_coke_extended_after_close_rebootstraps_active(self) -> None:
        """COKE_EXTENDED after a finished course re-bootstraps a fresh ACTIVE.

        Once a course closes, coke_event_id is cleared; a later COKE_EXTENDED
        (which always carries start_date) must start a NEW active course from
        that date with extension_count reset to 0 -- not silently carry the
        closed state nor crash on a None coke_start.
        """
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-04-01"},
            ),
            _ev(
                2,
                EventType.ACTION_COMPLETED,
                {"reason_code": "coke_course_finished", "end_date": "2026-04-21"},
                days_offset=20,
            ),
            _ev(
                3,
                EventType.COKE_EXTENDED,
                {"start_date": "2026-05-01", "full_ru": "продлено", "full_uz": "uz"},
                days_offset=30,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.ACTIVE
        assert result.coke_start == date(2026, 5, 1)
        assert result.extension_count == 0

    def test_period_cancelled_event_is_ignored(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {"reason_code": "period_cancelled"},
                days_offset=5,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.ACTIVE

    def test_coke_stopped_preserves_full_text(self) -> None:
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-07",
                    "full_ru": "Полное объяснение",
                    "full_uz": "To'liq tushuntirish",
                },
                days_offset=6,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.full_ru == "Полное объяснение"
        assert result.full_uz == "To'liq tushuntirish"
        assert result.closed_reason_ru == "Полное объяснение"

    def test_coke_finished_end_before_start_clamps_to_zero(self) -> None:
        """S55: max(0, ...) prevents negative total_days when end < start."""
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-10"},
            ),
            _ev(
                2,
                EventType.ACTION_COMPLETED,
                {"reason_code": "coke_course_finished", "end_date": "2026-05-08"},
                days_offset=1,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.FINISHED
        assert result.coke_total_days == 0

    def test_coke_stopped_end_before_start_clamps_to_zero(self) -> None:
        """S55: max(0, ...) prevents negative total_days when stop < start."""
        events = [
            _ev(
                1,
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-10"},
            ),
            _ev(
                2,
                EventType.ACTION_CANCELLED,
                {"reason_code": "stopped_coke", "stop_date": "2026-05-08"},
                days_offset=1,
            ),
        ]
        result = compute_coke(events, now=date(2026, 5, 17))
        assert result.kind == CokeKind.STOPPED
        assert result.coke_total_days == 0
