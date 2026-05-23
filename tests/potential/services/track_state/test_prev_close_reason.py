"""Tests that compute functions populate prev_close_reason on reopen cycles."""

from __future__ import annotations

from datetime import UTC, date, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode
from potential.services.track_state.analysis import compute_track_b
from potential.services.track_state.dif import compute_track_d
from potential.services.track_state.other import compute_track_c
from potential.services.track_state.period import compute_coke, compute_period

NOW = date(2026, 5, 23)
_TS = datetime(2026, 5, 1, tzinfo=UTC)
_ID = 0


def _ev(
    event_type: EventType,
    payload: dict | None = None,
    *,
    ev_id: int | None = None,
) -> CandidateEvent:
    global _ID
    _ID += 1
    return CandidateEvent(
        id=ev_id or _ID,
        contact_id=100,
        event_type=event_type,
        payload=payload or {},
        created_at=_TS,
        created_by=1,
    )


class TestPeriodPrevClose:
    def test_first_cycle_no_prev_close(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-05-28"},
            ),
        ]
        state = compute_period(events, now=NOW)
        assert state.prev_close_reason is None

    def test_reopen_after_period_started(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-05-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_COMPLETED,
                {"reason_code": ReasonCode.PERIOD_STARTED.value},
                ev_id=2,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-10"},
                ev_id=3,
            ),
        ]
        state = compute_period(events, now=NOW)
        assert state.prev_close_reason == "period_started"

    def test_reopen_after_period_cancelled(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-05-10"},
                ev_id=10,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {"reason_code": ReasonCode.PERIOD_CANCELLED.value},
                ev_id=11,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-10"},
                ev_id=12,
            ),
        ]
        state = compute_period(events, now=NOW)
        assert state.prev_close_reason == "period_cancelled"

    def test_double_reopen_carries_second_close_reason(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-04-01"},
                ev_id=100,
            ),
            _ev(
                EventType.ACTION_COMPLETED,
                {"reason_code": ReasonCode.PERIOD_STARTED.value},
                ev_id=101,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-05-01"},
                ev_id=102,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {"reason_code": ReasonCode.PERIOD_CANCELLED.value},
                ev_id=103,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "period_waiting", "expected_date": "2026-06-10"},
                ev_id=104,
            ),
        ]
        state = compute_period(events, now=NOW)
        assert state.prev_close_reason == "period_cancelled"


class TestCokePrevClose:
    def test_first_coke_no_prev_close(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
            ),
        ]
        state = compute_coke(events, now=NOW)
        assert state.prev_close_reason is None

    def test_reopen_after_coke_finished(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-04-01"},
                ev_id=20,
            ),
            _ev(
                EventType.ACTION_COMPLETED,
                {
                    "reason_code": ReasonCode.COKE_COURSE_FINISHED.value,
                    "end_date": "2026-04-21",
                },
                ev_id=21,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-10"},
                ev_id=22,
            ),
        ]
        state = compute_coke(events, now=NOW)
        assert state.prev_close_reason == "coke_course_finished"

    def test_reopen_after_coke_stopped(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-04-01"},
                ev_id=30,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": ReasonCode.STOPPED_COKE.value,
                    "stop_date": "2026-04-10",
                },
                ev_id=31,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-10"},
                ev_id=32,
            ),
        ]
        state = compute_coke(events, now=NOW)
        assert state.prev_close_reason == "stopped_coke"


class TestTrackCPrevClose:
    def test_first_other_no_prev_close(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "other", "end_date": "2026-05-30", "short_ru": "x"},
            ),
        ]
        state = compute_track_c(events, now=NOW)
        assert state.prev_close_reason is None

    def test_reopen_after_done(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "other", "end_date": "2026-05-10", "short_ru": "x"},
                ev_id=40,
            ),
            _ev(
                EventType.ACTION_COMPLETED,
                {"reason_code": ReasonCode.DONE.value},
                ev_id=41,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "other", "end_date": "2026-06-10", "short_ru": "y"},
                ev_id=42,
            ),
        ]
        state = compute_track_c(events, now=NOW)
        assert state.prev_close_reason == "done"

    def test_reopen_after_cancelled(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "other", "end_date": "2026-05-10", "short_ru": "x"},
                ev_id=50,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {"reason_code": ReasonCode.OTHER_CANCELLED.value},
                ev_id=51,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "other", "end_date": "2026-06-10", "short_ru": "y"},
                ev_id=52,
            ),
        ]
        state = compute_track_c(events, now=NOW)
        assert state.prev_close_reason == "other_cancelled"


class TestTrackDPrevClose:
    def test_first_dif_no_prev_close(self) -> None:
        events = [
            _ev(EventType.DIF_RESCHEDULED, {"new_date": "2026-06-01"}),
        ]
        state = compute_track_d(events)
        assert state.dif_prev_close is None

    def test_dif_reopen_after_injected(self) -> None:
        events = [
            _ev(EventType.DIF_RESCHEDULED, {"new_date": "2026-05-10"}, ev_id=60),
            _ev(EventType.DIF_INJECTED, {"date": "2026-05-10"}, ev_id=61),
            _ev(EventType.DIF_RESCHEDULED, {"new_date": "2026-06-14"}, ev_id=62),
        ]
        state = compute_track_d(events)
        assert state.dif_prev_close == "injected"

    def test_dif_reopen_after_skipped(self) -> None:
        events = [
            _ev(EventType.DIF_RESCHEDULED, {"new_date": "2026-05-10"}, ev_id=70),
            _ev(EventType.DIF_SKIPPED, {"skip_date": "2026-05-10"}, ev_id=71),
            _ev(EventType.DIF_RESCHEDULED, {"new_date": "2026-06-14"}, ev_id=72),
        ]
        state = compute_track_d(events)
        assert state.dif_prev_close == "skipped"

    def test_first_flight_no_prev_close(self) -> None:
        events = [
            _ev(EventType.FLIGHT_RESCHEDULED, {"new_date": "2026-06-01"}),
        ]
        state = compute_track_d(events)
        assert state.flight_prev_close is None

    def test_flight_reopen_after_not_flown(self) -> None:
        events = [
            _ev(EventType.FLIGHT_RESCHEDULED, {"new_date": "2026-05-10"}, ev_id=80),
            _ev(EventType.NOT_FLOWN, {"not_flown_date": "2026-05-10"}, ev_id=81),
            _ev(EventType.FLIGHT_RESCHEDULED, {"new_date": "2026-06-14"}, ev_id=82),
        ]
        state = compute_track_d(events)
        assert state.flight_prev_close == "not_flown"


class TestTrackBAnalysesPrevClose:
    def test_first_analysis_no_prev_close(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "analysis", "appointment_date": "2026-05-28"},
                ev_id=200,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason is None

    def test_retake_sets_prev_close(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "analysis",
                    "appointment_date": "2026-05-10",
                    "is_retake": True,
                },
                ev_id=210,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason == "retake"

    def test_retake_preserved_through_extension(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "analysis",
                    "appointment_date": "2026-05-10",
                    "is_retake": True,
                },
                ev_id=220,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 220,
                    "new_appointment_date": "2026-05-20",
                },
                ev_id=221,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason == "retake"

    def test_retake_preserved_through_submitted(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {
                    "kind": "analysis",
                    "appointment_date": "2026-05-10",
                    "is_retake": True,
                },
                ev_id=230,
            ),
            _ev(
                EventType.ANALYSIS_SUBMITTED,
                {"previous_event_id": 230, "submitted_at": "2026-05-10"},
                ev_id=231,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason == "retake"


class TestTrackBTreatmentPrevClose:
    def test_first_treatment_no_prev_close(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "treatment", "end_date": "2026-06-10", "short_ru": "x"},
                ev_id=300,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason is None

    def test_reopen_after_treatment_completed(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "treatment", "end_date": "2026-05-10", "short_ru": "x"},
                ev_id=310,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {"reason_code": ReasonCode.TREATMENT_COMPLETED.value},
                ev_id=311,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "treatment", "end_date": "2026-06-10", "short_ru": "y"},
                ev_id=312,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason == "treatment_completed"

    def test_reopen_after_not_treated(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "treatment", "end_date": "2026-05-10", "short_ru": "x"},
                ev_id=320,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {"reason_code": ReasonCode.NOT_TREATED.value},
                ev_id=321,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "treatment", "end_date": "2026-06-10", "short_ru": "y"},
                ev_id=322,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason == "not_treated"

    def test_treatment_prev_close_preserved_through_extension(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "treatment", "end_date": "2026-05-01", "short_ru": "x"},
                ev_id=330,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {"reason_code": ReasonCode.TREATMENT_COMPLETED.value},
                ev_id=331,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "treatment", "end_date": "2026-06-01", "short_ru": "y"},
                ev_id=332,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 332, "new_end_date": "2026-06-15"},
                ev_id=333,
            ),
        ]
        state = compute_track_b(events, now=NOW)
        assert state.prev_close_reason == "treatment_completed"
