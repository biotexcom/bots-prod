"""tests/potential/services/track_state/test_compute_doctor_2nd.py"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd

_NOW = date(2026, 7, 20)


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
        created_at=created_at or datetime(2026, 7, 15, tzinfo=UTC),
        created_by=1,
    )


def test_no_events_empty() -> None:
    assert compute_doctor_2nd([], now=_NOW).kind == TrackBStageKind.EMPTY


def test_non_donor_program_still_shows_history() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
        )
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.scheduled_date == date(2026, 7, 20)


def test_doctor_2nd_scheduled_activates() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
        )
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.scheduled_date == date(2026, 7, 20)


def test_donor_verdict_ok() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=2,
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 7, 20)


def test_donor_verdict_rejected() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {
                "previous_event_id": 1,
                "verdict": "rejected",
                "donor_full_ru": "Не подходит",
                "donor_full_uz": "Mos emas",
            },
            ev_id=2,
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert result.donor_full_ru == "Не подходит"


def test_scheduled_event_id_stored() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=42,
        )
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.ACTIVE
    assert result.scheduled_event_id == 42


def test_scheduled_event_id_cleared_on_ok() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=2,
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.scheduled_event_id is None


def test_contact_rejected_closes_active() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=2,
            created_at=datetime(2026, 7, 18, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 7, 18)
    assert result.scheduled_date == date(2026, 7, 20)
    assert result.scheduled_event_id is None


def test_contact_rejected_skips_already_closed() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=2,
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=3,
            created_at=datetime(2026, 7, 21, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 7, 20)


def test_contact_rejected_skips_empty() -> None:
    events = [
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=1,
            created_at=datetime(2026, 7, 18, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.EMPTY


def test_stale_verdict_after_rejection_ignored() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=2,
            created_at=datetime(2026, 7, 18, tzinfo=UTC),
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 1, "verdict": "ok"},
            ev_id=3,
            created_at=datetime(2026, 7, 20, tzinfo=UTC),
        ),
    ]
    result = compute_doctor_2nd(events, now=_NOW)
    assert result.kind == TrackBStageKind.CLOSED_SUCCESS
    assert result.closed_at == date(2026, 7, 18)


def test_new_analysis_cycle_preserves_doctor_2nd() -> None:
    """S44: new analysis cycle does NOT reset active doctor_2nd (S36 independence)."""
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-20"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-08-01"},
            ev_id=2,
        ),
    ]
    state = compute_doctor_2nd(events, now=_NOW)
    assert state.kind == TrackBStageKind.ACTIVE
    assert state.scheduled_date == date(2026, 7, 20)


def test_donor_ok_sets_closed_event_id_to_verdict_event() -> None:
    # Bug 5 gotcha: closed_event_id is the DONOR-VERDICT event id, not the
    # schedule id, so the idle tie-break sorts by the real close.
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
            ev_id=100,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 100, "verdict": "ok"},
            ev_id=600,
            created_at=datetime(2026, 7, 12, tzinfo=UTC),
        ),
    ]
    state = compute_doctor_2nd(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.closed_event_id == 600


def test_donor_rejected_sets_closed_event_id() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
            ev_id=100,
        ),
        _ev(
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 100, "verdict": "rejected"},
            ev_id=650,
            created_at=datetime(2026, 7, 13, tzinfo=UTC),
        ),
    ]
    state = compute_doctor_2nd(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert state.closed_event_id == 650


def test_contact_rejected_sets_closed_event_id() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
            ev_id=100,
        ),
        _ev(
            EventType.CONTACT_REJECTED,
            {},
            ev_id=700,
            created_at=datetime(2026, 7, 14, tzinfo=UTC),
        ),
    ]
    state = compute_doctor_2nd(events, now=_NOW)
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.closed_event_id == 700


class TestActionExtended:
    """[📅 Перенести] — ACTION_EXTENDED on the doctor_2nd schedule chain."""

    def test_reschedule_moves_date_and_head(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 1,
                    "new_scheduled_date": "2026-07-20",
                    "full_ru": "Заболела",
                    "full_uz": "Kasal bo'ldi",
                },
                ev_id=2,
            ),
        ]
        r = compute_doctor_2nd(events, now=_NOW)
        assert r.kind == TrackBStageKind.ACTIVE
        assert r.scheduled_date == date(2026, 7, 20)
        assert r.scheduled_event_id == 2  # head moves — verdict writers read this
        assert r.extension_count == 1
        assert r.full_ru == "Заболела" and r.full_uz == "Kasal bo'ldi"

    def test_repeat_reschedule_chains_off_head_and_overwrites_reason(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 1,
                    "new_scheduled_date": "2026-07-20",
                    "full_ru": "A",
                    "full_uz": "A",
                },
                ev_id=2,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 2,
                    "new_scheduled_date": "2026-07-25",
                    "full_ru": "B",
                    "full_uz": "B",
                },
                ev_id=3,
            ),
        ]
        r = compute_doctor_2nd(events, now=_NOW)
        assert r.extension_count == 2
        assert r.scheduled_event_id == 3
        assert r.full_ru == "B"  # overwritten, not accumulated

    def test_foreign_extension_ignored(self) -> None:
        # An analyses-chain ACTION_EXTENDED must not touch the donor stage (S44).
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 99, "new_scheduled_date": "2026-07-20"},
                ev_id=2,
            ),
        ]
        r = compute_doctor_2nd(events, now=_NOW)
        assert r.scheduled_date == date(2026, 7, 10)
        assert r.extension_count == 0

    def test_verdict_after_reschedule_closes_via_head(self) -> None:
        # (a) fresh verdict chained to the new head closes the stage.
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 1, "new_scheduled_date": "2026-07-20"},
                ev_id=2,
            ),
            _ev(
                EventType.ANALYSIS_DONOR_RESULT,
                {"previous_event_id": 2, "verdict": "ok"},
                ev_id=3,
            ),
        ]
        r = compute_doctor_2nd(events, now=_NOW)
        assert r.kind == TrackBStageKind.CLOSED_SUCCESS

    def test_verdict_with_pre_reschedule_id_still_closes(self) -> None:
        # (b) verdict carrying the ORIGINAL schedule id (stale FSM stash taken
        # before a concurrent reschedule) STILL closes — chain accepts any id.
        # The rejection reason lives in donor_full_*; the ACTIVE reschedule
        # reason (full_*) does not survive the close.
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {
                    "previous_event_id": 1,
                    "new_scheduled_date": "2026-07-20",
                    "full_ru": "Перенос",
                    "full_uz": "Ko'chirish",
                },
                ev_id=2,
            ),
            _ev(
                EventType.ANALYSIS_DONOR_RESULT,
                {"previous_event_id": 1, "verdict": "rejected", "full_ru": "X"},
                ev_id=3,
            ),
        ]
        r = compute_doctor_2nd(events, now=_NOW)
        assert r.kind == TrackBStageKind.CLOSED_NEGATIVE
        assert r.donor_full_ru == "X"
        assert r.full_ru == ""  # reschedule reason gone with the close

    def test_extension_after_close_ignored(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
                ev_id=1,
            ),
            _ev(
                EventType.ANALYSIS_DONOR_RESULT,
                {"previous_event_id": 1, "verdict": "ok"},
                ev_id=2,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 1, "new_scheduled_date": "2026-07-20"},
                ev_id=3,
            ),
        ]
        r = compute_doctor_2nd(events, now=_NOW)
        assert r.kind == TrackBStageKind.CLOSED_SUCCESS

    def test_contact_rejected_force_close_ignores_pending_extension_chain(self) -> None:
        # CONTACT_REJECTED while ACTIVE force-closes; a later extension on the
        # old chain stays ignored (chain reset on close).
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "doctor_2nd", "scheduled_date": "2026-07-10"},
                ev_id=1,
            ),
            _ev(
                EventType.CONTACT_REJECTED,
                {"reason_code": "doctor_reject"},
                ev_id=2,
            ),
            _ev(
                EventType.ACTION_EXTENDED,
                {"previous_event_id": 1, "new_scheduled_date": "2026-07-20"},
                ev_id=3,
            ),
        ]
        r = compute_doctor_2nd(events, now=_NOW)
        assert r.kind == TrackBStageKind.CLOSED_SUCCESS


def test_sent_to_doctor_donor_activates_blue_wait() -> None:
    ev = _ev(
        EventType.SENT_TO_DOCTOR,
        {"duty": "donor_verdict", "send_id": 7},
        created_at=datetime(2026, 7, 14, 21, 30, tzinfo=UTC),
    )
    state = compute_doctor_2nd([ev], now=_NOW)
    assert state.kind == TrackBStageKind.ACTIVE
    assert state.awaiting_conclusion is True
    assert state.sent_on == date(2026, 7, 15)
    assert state.send_id == 7


def test_sent_to_doctor_surrogate_ignored_by_doctor_2nd() -> None:
    ev = _ev(EventType.SENT_TO_DOCTOR, {"duty": "surrogate_verdict", "send_id": 7})
    state = compute_doctor_2nd([ev], now=_NOW)
    assert state.kind == TrackBStageKind.EMPTY
    assert state.awaiting_conclusion is False
