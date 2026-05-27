"""S57 Bugfix 1: kind is derived from per-stage kinds, not written by constructors."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind, TrackStateKind
from potential.services.track_state.analysis import compute_track_b


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    when: datetime,
    contact_id: int = 1,
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": event_id,
            "contact_id": contact_id,
            "event_type": event_type.value,
            "payload": payload,
            "created_at": when,
            "created_by": 8600100901,
        },
    )


class TestDerivedKindFromPerStageKinds:
    """S57: kind is derived at end of fold, not set in ACTIVE constructors."""

    def test_analyses_only_derives_analysis_active(self) -> None:
        e = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        state = compute_track_b([e], now=date(2026, 4, 30))
        assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
        assert state.analyses_kind == TrackBStageKind.ACTIVE

    def test_doctor_1st_only_derives_analysis_active(self) -> None:
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        d1 = _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-05-10"},
            datetime(2026, 4, 29, 10, tzinfo=UTC),
        )
        state = compute_track_b([a, d1], now=date(2026, 5, 1))
        assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
        assert state.doctor_1st_kind == TrackBStageKind.ACTIVE

    def test_treatment_active_derives_treatment_active(self) -> None:
        t = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-01"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        )
        state = compute_track_b([t], now=date(2026, 5, 5))
        assert state.kind is TrackStateKind.TREATMENT_ACTIVE
        assert state.treatment_kind == TrackBStageKind.ACTIVE

    def test_doctor_2nd_derives_waiting_donor_verdict(self) -> None:
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        d2 = _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-05-20"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        )
        state = compute_track_b(
            [a, d2],
            now=date(2026, 5, 5),
            program_type="surrogate_donor",
        )
        assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT
        assert state.doctor_2nd_kind == TrackBStageKind.ACTIVE

    def test_treatment_wins_over_analyses_in_derivation(self) -> None:
        """When both treatment + analyses active, kind = TREATMENT_ACTIVE."""
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        s = _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-01"},
            datetime(2026, 5, 1, 14, tzinfo=UTC),
        )
        r = _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 5, 3, 10, tzinfo=UTC),
        )
        t = _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-01"},
            datetime(2026, 5, 3, 10, 1, tzinfo=UTC),
        )
        new_a = _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10", "is_retake": False},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        )
        state = compute_track_b([a, s, r, t, new_a], now=date(2026, 5, 15))
        assert state.kind is TrackStateKind.TREATMENT_ACTIVE
        assert state.analyses_kind == TrackBStageKind.ACTIVE
        assert state.treatment_kind == TrackBStageKind.ACTIVE

    def test_closed_state_preserved_in_derivation(self) -> None:
        """When all per-stage kinds are non-ACTIVE, kind falls through to state.kind."""
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        c = _ev(
            2,
            EventType.ACTION_CANCELLED,
            {"previous_event_id": 1, "reason_code": "no_show"},
            datetime(2026, 5, 1, 16, tzinfo=UTC),
        )
        state = compute_track_b([a, c], now=date(2026, 5, 2))
        assert state.kind is TrackStateKind.CLOSED_NEGATIVE

    def test_empty_derives_empty(self) -> None:
        state = compute_track_b([], now=date(2026, 5, 1))
        assert state.kind is TrackStateKind.EMPTY

    def test_doctor_1st_from_empty_rebuilds_state(self) -> None:
        """Design §1.2: doctor_1st scheduling from EMPTY state rebuilds state."""
        d1 = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        )
        state = compute_track_b([d1], now=date(2026, 5, 5))
        assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
        assert state.substage == "doctor_1st_waiting"
        assert state.doctor_1st_kind == TrackBStageKind.ACTIVE

    def test_doctor_1st_during_treatment_does_not_rebuild(self) -> None:
        """§1.2: doctor_1st scheduling when treatment active skips rebuild."""
        t = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-01"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        )
        d1 = _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-05-10"},
            datetime(2026, 5, 2, 10, tzinfo=UTC),
        )
        state = compute_track_b([t, d1], now=date(2026, 5, 5))
        assert state.kind is TrackStateKind.TREATMENT_ACTIVE
        assert state.doctor_1st_kind == TrackBStageKind.ACTIVE
        assert state.treatment_kind == TrackBStageKind.ACTIVE
        assert state.treatment_end_date == date(2026, 6, 1)

    def test_doctor_1st_rescheduling_does_not_rebuild_state(self) -> None:
        """§1.2: re-scheduling doctor_1st when active does not rebuild."""
        d1_first = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        )
        d1_resched = _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-05-15"},
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        )
        state = compute_track_b([d1_first, d1_resched], now=date(2026, 5, 6))
        assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
        assert state.doctor_1st_kind == TrackBStageKind.ACTIVE


class TestPostFoldOverduePriority:
    """S57: treatment overdue checked BEFORE analyses overdue (design §1.16)."""

    def test_treatment_overdue_computed_when_both_active(self) -> None:
        """Treatment + analyses both active → treatment overdue wins."""
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        s = _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-01"},
            datetime(2026, 5, 1, 14, tzinfo=UTC),
        )
        r = _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 5, 3, 10, tzinfo=UTC),
        )
        t = _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-05-10"},
            datetime(2026, 5, 3, 10, 1, tzinfo=UTC),
        )
        new_a = _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        )
        state = compute_track_b([a, s, r, t, new_a], now=date(2026, 5, 15))
        assert state.kind is TrackStateKind.TREATMENT_ACTIVE
        assert state.overdue_days == 5

    def test_doctor_1st_only_no_appointment_no_overdue(self) -> None:
        """doctor_1st from direct scheduling has no appointment_date → 0 overdue."""
        d1 = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-05-01"},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        state = compute_track_b([d1], now=date(2026, 5, 6))
        assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
        assert state.doctor_1st_kind == TrackBStageKind.ACTIVE
        assert state.overdue_days == 0
        assert state.appointment_date is None


class TestRetakeResetsActivetreatment:
    """S57: retake analysis resets treatment_kind when treatment is active."""

    def test_retake_during_treatment_resets_treatment_kind(self) -> None:
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        s = _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-01"},
            datetime(2026, 5, 1, 14, tzinfo=UTC),
        )
        r = _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 5, 3, 10, tzinfo=UTC),
        )
        t = _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-01"},
            datetime(2026, 5, 3, 10, 1, tzinfo=UTC),
        )
        retake = _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10", "is_retake": True},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        )
        state = compute_track_b([a, s, r, t, retake], now=date(2026, 5, 15))
        assert state.treatment_kind == TrackBStageKind.EMPTY
        assert state.analyses_kind == TrackBStageKind.ACTIVE
        assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
        assert state.is_retake is True

    def test_non_retake_during_treatment_preserves_treatment(self) -> None:
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        s = _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-05-01"},
            datetime(2026, 5, 1, 14, tzinfo=UTC),
        )
        r = _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 5, 3, 10, tzinfo=UTC),
        )
        t = _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-01"},
            datetime(2026, 5, 3, 10, 1, tzinfo=UTC),
        )
        new_a = _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-10", "is_retake": False},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        )
        state = compute_track_b([a, s, r, t, new_a], now=date(2026, 5, 15))
        assert state.treatment_kind == TrackBStageKind.ACTIVE
        assert state.kind is TrackStateKind.TREATMENT_ACTIVE


class TestTreatmentWinsOverDoctor2ndInDerivation:
    """S57: treatment > doctor_2nd in derivation priority chain."""

    def test_treatment_active_with_doctor_2nd_active_derives_treatment(self) -> None:
        a = _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
            datetime(2026, 4, 28, 10, tzinfo=UTC),
        )
        d2 = _ev(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-05-20"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        )
        t = _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-01"},
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        )
        state = compute_track_b(
            [a, d2, t],
            now=date(2026, 5, 10),
            program_type="surrogate_donor",
        )
        assert state.kind is TrackStateKind.TREATMENT_ACTIVE
        assert state.treatment_kind == TrackBStageKind.ACTIVE
        assert state.doctor_2nd_kind == TrackBStageKind.ACTIVE
