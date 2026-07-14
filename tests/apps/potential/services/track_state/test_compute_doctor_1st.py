"""tests/potential/services/track_state/test_compute_doctor_1st.py"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st

_NOW = date(2026, 6, 10)


def _ev(
    event_type: EventType,
    payload: dict[str, object],
    *,
    ev_id: int = 1,
    created_at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=created_at or datetime(2026, 6, 10, tzinfo=UTC),
        created_by=1,
    )


def test_no_events_empty() -> None:
    assert compute_doctor_1st([], now=_NOW).kind == TrackBStageKind.EMPTY


def test_analysis_submitted_does_not_activate() -> None:
    """Doctor_1st is INDEPENDENT — ANALYSIS_SUBMITTED does NOT activate it."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-25"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-25"},
            ev_id=2,
        ),
    ]
    assert compute_doctor_1st(events, now=_NOW).kind == TrackBStageKind.EMPTY


def test_doctor_1st_scheduled_activates() -> None:
    """Manager clicks 🥼 → calendar → ACTION_SCHEDULED(kind=doctor_1st)."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
    ]
    result = compute_doctor_1st(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.scheduled_date == date(2026, 6, 10)


def test_verdict_ok() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=2,
            created_at=datetime(2026, 6, 10, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_1st(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.verdict == "ok"
    assert result.closed_at == date(2026, 6, 10)


def test_verdict_treatment_needed() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": "treatment_needed"},
            ev_id=2,
            created_at=datetime(2026, 6, 10, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_1st(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.verdict == "treatment_needed"


def test_verdict_rejected() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 1,
                "verdict": "rejected",
                "full_ru": "ИМТ высокий",
                "full_uz": "BMI yuqori",
            },
            ev_id=2,
            created_at=datetime(2026, 6, 10, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_1st(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert result.verdict == "rejected"
    assert result.full_ru == "ИМТ высокий"


def test_new_analysis_cycle_preserves_doctor_1st() -> None:
    """S44: new analysis cycle does NOT reset active doctor_1st (S36 independence)."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-07-01"},
            ev_id=2,
        ),
    ]
    state = compute_doctor_1st(events, now=_NOW)
    assert state.kind == TrackBStageKind.ACTIVE
    assert state.scheduled_date == date(2026, 6, 10)


def test_re_entry_after_closed() -> None:
    """After CLOSED, new ACTION_SCHEDULED(kind=doctor_1st) starts fresh."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=2,
        ),
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-18"},
            ev_id=3,
        ),
    ]
    result = compute_doctor_1st(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.scheduled_date == date(2026, 6, 18)


class TestBug14ScheduledEventId:
    def test_active_state_has_scheduled_event_id(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=42,
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.kind == TrackBStageKind.ACTIVE
        assert state.scheduled_event_id == 42

    def test_closed_state_has_none_scheduled_event_id(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=42,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 42, "verdict": "ok"},
                ev_id=99,
                created_at=datetime(2026, 6, 10, tzinfo=UTC),
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.kind == TrackBStageKind.CLOSED_SUCCESS
        assert state.scheduled_event_id is None

    def test_empty_state_has_none_scheduled_event_id(self) -> None:
        state = compute_doctor_1st([], now=_NOW)
        assert state.scheduled_event_id is None

    def test_re_entry_updates_scheduled_event_id(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=10,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 10, "verdict": "ok"},
                ev_id=20,
                created_at=datetime(2026, 6, 5, tzinfo=UTC),
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-15"},
                ev_id=30,
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.kind == TrackBStageKind.ACTIVE
        assert state.scheduled_event_id == 30


class TestMutationGuards:
    def test_duplicate_result_on_closed_event_ignored(self) -> None:
        """Guard: active_event_id=None after close prevents double-close."""
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=10,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 10, "verdict": "ok"},
                ev_id=20,
                created_at=datetime(2026, 6, 5, tzinfo=UTC),
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 10, "verdict": "rejected"},
                ev_id=30,
                created_at=datetime(2026, 6, 6, tzinfo=UTC),
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.kind == TrackBStageKind.CLOSED_SUCCESS
        assert state.verdict == "ok"

    def test_mismatched_previous_event_id_ignored(self) -> None:
        """Guard: ANALYSIS_RESULT with wrong previous_event_id is skipped."""
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=10,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 999, "verdict": "ok"},
                ev_id=20,
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.kind == TrackBStageKind.ACTIVE
        assert state.scheduled_event_id == 10

    def test_unknown_verdict_stays_active(self) -> None:
        """Guard: unknown verdict string leaves state ACTIVE."""
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=10,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 10, "verdict": "unknown_value"},
                ev_id=20,
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.kind == TrackBStageKind.ACTIVE

    def test_analysis_cycle_preserves_scheduled_event_id(self) -> None:
        """S44: analysis cycle does NOT clear doctor_1st scheduled_event_id."""
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=10,
            ),
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "analysis", "appointment_date": "2026-07-01"},
                ev_id=20,
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.kind == TrackBStageKind.ACTIVE
        assert state.scheduled_event_id == 10

    def test_closed_preserves_scheduled_date(self) -> None:
        """Guard: closing sets closed_at but keeps scheduled_date."""
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
                ev_id=10,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 10, "verdict": "rejected", "full_ru": "X"},
                ev_id=20,
                created_at=datetime(2026, 6, 5, tzinfo=UTC),
            ),
        ]
        state = compute_doctor_1st(events, now=_NOW)
        assert state.scheduled_date == date(2026, 6, 1)
        assert state.closed_at == date(2026, 6, 5)


def test_verdict_ok_sets_closed_event_id() -> None:
    # Bug 5: the ANALYSIS_RESULT event id is the close id for the idle tie-break.
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
            ev_id=100,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 100, "verdict": "ok"},
            ev_id=500,
            created_at=datetime(2026, 6, 5, tzinfo=UTC),
        ),
    ]
    state = compute_doctor_1st(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.closed_event_id == 500


def test_verdict_rejected_sets_closed_event_id() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-01"},
            ev_id=100,
        ),
        _ev(
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 100, "verdict": "rejected"},
            ev_id=550,
            created_at=datetime(2026, 6, 6, tzinfo=UTC),
        ),
    ]
    state = compute_doctor_1st(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert state.closed_event_id == 550


class TestActionExtended:
    """[📅 Перенести] — ACTION_EXTENDED on the doctor_1st schedule chain."""

    def test_reschedule_moves_date_and_head(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 1,
                    "new_scheduled_date": "2026-06-20",
                    "full_ru": "Заболела",
                    "full_uz": "Kasal bo'ldi",
                },
                ev_id=2,
            ),
        ]
        r = compute_doctor_1st(events, now=_NOW)
        assert r.kind == TrackBStageKind.ACTIVE
        assert r.scheduled_date == date(2026, 6, 20)
        assert r.scheduled_event_id == 2  # head moves — verdict writers read this
        assert r.extension_count == 1
        assert r.full_ru == "Заболела" and r.full_uz == "Kasal bo'ldi"

    def test_repeat_reschedule_chains_off_head_and_overwrites_reason(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 1,
                    "new_scheduled_date": "2026-06-20",
                    "full_ru": "A",
                    "full_uz": "A",
                },
                ev_id=2,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 2,
                    "new_scheduled_date": "2026-06-25",
                    "full_ru": "B",
                    "full_uz": "B",
                },
                ev_id=3,
            ),
        ]
        r = compute_doctor_1st(events, now=_NOW)
        assert r.extension_count == 2
        assert r.scheduled_event_id == 3
        assert r.full_ru == "B"  # overwritten, not accumulated

    def test_foreign_extension_ignored(self) -> None:
        # An analyses-chain ACTION_EXTENDED must not touch the doctor stage (S44).
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 99, "new_scheduled_date": "2026-06-20"},
                ev_id=2,
            ),
        ]
        r = compute_doctor_1st(events, now=_NOW)
        assert r.scheduled_date == date(2026, 6, 10)
        assert r.extension_count == 0

    def test_verdict_after_reschedule_closes_via_head(self) -> None:
        # (a) fresh verdict chained to the new head closes the stage.
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 1, "new_scheduled_date": "2026-06-20"},
                ev_id=2,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 2, "verdict": "ok"},
                ev_id=3,
            ),
        ]
        result = compute_doctor_1st(events, now=_NOW)
        assert result.kind == TrackBStageKind.CLOSED_SUCCESS

    def test_verdict_with_pre_reschedule_id_still_closes(self) -> None:
        # (b) verdict carrying the ORIGINAL schedule id (stale FSM stash taken
        # before a concurrent reschedule) STILL closes — chain accepts any id.
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 1, "new_scheduled_date": "2026-06-20"},
                ev_id=2,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {
                    "previous_event_id": 1,
                    "verdict": "rejected",
                    "full_ru": "X",
                    "full_uz": "X",
                },
                ev_id=3,
            ),
        ]
        r = compute_doctor_1st(events, now=_NOW)
        assert r.kind == TrackBStageKind.CLOSED_NEGATIVE
        assert r.full_ru == "X"  # rejection reason replaces the reschedule reason

    def test_extension_after_close_ignored(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_1st", "scheduled_date": "2026-06-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ANALYSIS_RESULT,
                {"previous_event_id": 1, "verdict": "ok"},
                ev_id=2,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 1, "new_scheduled_date": "2026-06-20"},
                ev_id=3,
            ),
        ]
        result = compute_doctor_1st(events, now=_NOW)
        assert result.kind == TrackBStageKind.CLOSED_SUCCESS


def test_sent_to_doctor_surrogate_activates_blue_wait() -> None:
    # ф4: SENT_TO_DOCTOR(surrogate_verdict) → the blue «ждём заключение» state,
    # sent_on in Tashkent (a 21:30 UTC event is the NEXT business day in UZ).
    ev = _ev(
        EventType.SENT_TO_DOCTOR,
        {"duty": "surrogate_verdict", "send_id": 42},
        created_at=datetime(2026, 7, 14, 21, 30, tzinfo=UTC),
    )
    state = compute_doctor_1st([ev], now=_NOW)
    assert state.kind == TrackBStageKind.ACTIVE
    assert state.awaiting_conclusion is True
    assert state.sent_on == date(2026, 7, 15)  # Tashkent +5 rolls the day
    assert state.send_id == 42


def test_sent_to_doctor_donor_ignored_by_doctor_1st() -> None:
    ev = _ev(EventType.SENT_TO_DOCTOR, {"duty": "donor_verdict", "send_id": 42})
    state = compute_doctor_1st([ev], now=_NOW)
    assert state.kind == TrackBStageKind.EMPTY
    assert state.awaiting_conclusion is False


def test_sent_to_doctor_malformed_send_id_tolerant() -> None:
    ev = _ev(EventType.SENT_TO_DOCTOR, {"duty": "surrogate_verdict", "send_id": "x"})
    state = compute_doctor_1st([ev], now=_NOW)
    assert state.awaiting_conclusion is True
    assert state.send_id is None  # garbage → None, never a crash
