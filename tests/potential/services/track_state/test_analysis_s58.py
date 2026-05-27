"""S58 Bugfix 1: treatment path → doctor_2nd → donor_result must close."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind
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


def test_treatment_path_donor_result_rejected_closes_doctor_2nd() -> None:
    """Contact id=67 scenario: treatment_needed → doctor_2nd → donor_result(rejected).

    Before fix: _doctor_2nd_kind stays ACTIVE (donor_result skipped by chain check).
    After fix: _doctor_2nd_kind = CLOSED_NEGATIVE.
    """
    events = [
        _ev(
            848,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-04-01", "is_retake": False},
            datetime(2026, 4, 1, 10, tzinfo=UTC),
        ),
        _ev(
            849,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 848,
                "submitted_at": "2026-04-05",
                "result_date": "2026-04-10",
            },
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            850,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 849, "verdict": "treatment_needed"},
            datetime(2026, 4, 10, 10, tzinfo=UTC),
        ),
        _ev(
            851,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-05-10"},
            datetime(2026, 4, 11, 10, tzinfo=UTC),
        ),
        _ev(
            856,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-05-20"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            857,
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 856, "verdict": "rejected"},
            datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 25), program_type="surrogate_donor"
    )
    assert state.doctor_2nd_kind == TrackBStageKind.CLOSED_NEGATIVE


def test_treatment_path_donor_result_ok_closes_doctor_2nd() -> None:
    """Same path but donor_result(ok) → CLOSED_SUCCESS."""
    events = [
        _ev(
            848,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-04-01", "is_retake": False},
            datetime(2026, 4, 1, 10, tzinfo=UTC),
        ),
        _ev(
            849,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 848,
                "submitted_at": "2026-04-05",
                "result_date": "2026-04-10",
            },
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            850,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 849, "verdict": "treatment_needed"},
            datetime(2026, 4, 10, 10, tzinfo=UTC),
        ),
        _ev(
            851,
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-05-10"},
            datetime(2026, 4, 11, 10, tzinfo=UTC),
        ),
        _ev(
            856,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-05-20"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            857,
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 856, "verdict": "ok"},
            datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 25), program_type="surrogate_donor"
    )
    assert state.doctor_2nd_kind == TrackBStageKind.CLOSED_SUCCESS


def test_normal_path_still_works_after_fix() -> None:
    """ok → doctor_2nd → donor_result must still work (regression guard)."""
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-04-01", "is_retake": False},
            datetime(2026, 4, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-04-05",
                "result_date": "2026-04-10",
            },
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "ok"},
            datetime(2026, 4, 10, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-05-01"},
            datetime(2026, 4, 15, 10, tzinfo=UTC),
        ),
        _ev(
            5,
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 3, "verdict": "ok"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 5), program_type="surrogate_donor"
    )
    assert state.doctor_2nd_kind == TrackBStageKind.CLOSED_SUCCESS


def test_doctor_2nd_event_id_reset_after_processing() -> None:
    """After donor_result is processed, doctor_2nd_event_id must be None.

    Verify by running a second analysis cycle — a stale anchor must not
    match a new donor_result.
    """
    events = [
        # First cycle: treatment_needed → doctor_2nd → donor_result(rejected)
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-03-01", "is_retake": False},
            datetime(2026, 3, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 1,
                "submitted_at": "2026-03-05",
                "result_date": "2026-03-10",
            },
            datetime(2026, 3, 5, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 3, 10, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-03-20"},
            datetime(2026, 3, 12, 10, tzinfo=UTC),
        ),
        _ev(
            5,
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 4, "verdict": "rejected"},
            datetime(2026, 3, 20, 10, tzinfo=UTC),
        ),
        # Second cycle: new analysis — doctor_2nd_event_id must be reset
        _ev(
            10,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-04-01", "is_retake": True},
            datetime(2026, 4, 1, 10, tzinfo=UTC),
        ),
        _ev(
            11,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 10,
                "submitted_at": "2026-04-05",
                "result_date": "2026-04-10",
            },
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            12,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 11, "verdict": "ok"},
            datetime(2026, 4, 10, 10, tzinfo=UTC),
        ),
        _ev(
            13,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-04-20"},
            datetime(2026, 4, 12, 10, tzinfo=UTC),
        ),
        _ev(
            14,
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 12, "verdict": "ok"},
            datetime(2026, 4, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 4, 25), program_type="surrogate_donor"
    )
    assert state.doctor_2nd_kind == TrackBStageKind.CLOSED_SUCCESS
