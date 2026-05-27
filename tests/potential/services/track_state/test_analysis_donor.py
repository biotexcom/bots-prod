"""compute_track_b donor-verdict branches (Phase S15a/S55).

Tests the surrogate-donor fold: 1st ok → CLOSED_SUCCESS,
doctor_2nd scheduling → WAITING_DONOR_VERDICT, and donor verdict resolution.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackStateKind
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


# ── helpers ──────────────────────────────────────────────────────────────


def _appointment(eid: int = 1, appt_date: str = "2026-05-10") -> CandidateEvent:
    return _ev(
        eid,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": appt_date, "is_retake": False},
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )


def _submitted(eid: int = 2, prev: int = 1) -> CandidateEvent:
    return _ev(
        eid,
        EventType.ANALYSIS_SUBMITTED,
        {
            "previous_event_id": prev,
            "submitted_at": "2026-05-10",
            "result_date": "2026-05-15",
        },
        datetime(2026, 5, 10, 10, tzinfo=UTC),
    )


def _verdict_ok(eid: int = 3, prev: int = 2) -> CandidateEvent:
    return _ev(
        eid,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": prev, "verdict": "ok"},
        datetime(2026, 5, 15, 10, tzinfo=UTC),
    )


def _donor_result(
    eid: int = 4,
    prev_analysis_result_id: int = 3,
    verdict: str = "ok",
    *,
    donor_expected_at: str = "2026-05-22",
    full_ru: str = "",
    full_uz: str = "",
) -> CandidateEvent:
    payload: dict[str, Any] = {
        "previous_event_id": prev_analysis_result_id,
        "verdict": verdict,
        "donor_expected_at": donor_expected_at,
    }
    if verdict == "rejected":
        payload.update(
            full_ru=full_ru,
            full_uz=full_uz,
            original_lang="ru",
            normalized_by_llm=True,
        )
    return _ev(
        eid,
        EventType.ANALYSIS_DONOR_RESULT,
        payload,
        datetime(2026, 5, 20, 10, tzinfo=UTC),
    )


# ── 1. Surrogate donor: 1st ok → CLOSED_SUCCESS, then doctor_2nd → WAITING ──


def _doctor_2nd(eid: int = 20, scheduled_date: str = "2026-05-20") -> CandidateEvent:
    return _ev(
        eid,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_2nd", "scheduled_date": scheduled_date},
        datetime(2026, 5, 16, 10, tzinfo=UTC),
    )


def test_first_ok_surrogate_donor_no_doctor_2nd_is_closed_success() -> None:
    """S55: analysis_result ok WITHOUT doctor_2nd → CLOSED_SUCCESS, not WAITING."""
    events = [_appointment(), _submitted(), _verdict_ok()]
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_1st"
    assert state.verdict == "ok"


def test_first_ok_surrogate_donor_with_doctor_2nd_becomes_waiting() -> None:
    """S55: analysis_result ok WITH doctor_2nd → WAITING_DONOR_VERDICT."""
    events = [_appointment(), _submitted(), _verdict_ok(), _doctor_2nd()]
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT
    assert state.substage == "donor_2nd_waiting"
    assert state.verdict == "ok"


def test_first_ok_surrogate_only_stays_closed_success() -> None:
    events = [_appointment(), _submitted(), _verdict_ok()]
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate",
    )
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_1st"


def test_first_ok_no_program_type_stays_closed_success() -> None:
    events = [_appointment(), _submitted(), _verdict_ok()]
    state = compute_track_b(events, now=date(2026, 5, 17), program_type=None)
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_1st"


# ── 2. Donor verdict OK → CLOSED_SUCCESS ────────────────────────────────


def test_donor_verdict_ok_becomes_closed_success() -> None:
    events = [
        _appointment(),
        _submitted(),
        _verdict_ok(),
        _donor_result(verdict="ok"),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_2nd"
    assert state.verdict == "ok"


# ── 3. Donor verdict rejected → CLOSED_SUCCESS (downgrade) ──────────────


def test_donor_verdict_rejected_becomes_closed_success_downgrade() -> None:
    events = [
        _appointment(),
        _submitted(),
        _verdict_ok(),
        _donor_result(
            verdict="rejected",
            full_ru="АМГ ниже нормы для донорства",
            full_uz="AMG donorlik uchun normadan past",
        ),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_2nd"
    assert state.verdict == "rejected"
    assert state.donor_full_ru == "АМГ ниже нормы для донорства"
    assert state.donor_full_uz == "AMG donorlik uchun normadan past"


# ── 4. Treatment then retake then donor ──────────────────────────────────


def test_treatment_retake_then_donor_verdict() -> None:
    events = [
        _appointment(eid=1, appt_date="2026-04-10"),
        _submitted(eid=2, prev=1),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 4, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "full_ru": "Лечение",
                "full_uz": "Davolanish",
                "end_date": "2026-04-30",
            },
            datetime(2026, 4, 15, 10, 1, tzinfo=UTC),
        ),
        _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-05-05", "is_retake": True},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            6,
            EventType.ANALYSIS_SUBMITTED,
            {
                "previous_event_id": 5,
                "submitted_at": "2026-05-05",
                "result_date": "2026-05-10",
            },
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        ),
        _ev(
            7,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 6, "verdict": "ok"},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
        _donor_result(eid=8, prev_analysis_result_id=7, verdict="ok"),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_2nd"


# ── 5. Donor event with wrong chain is ignored ──────────────────────────


def test_donor_event_wrong_chain_ignored() -> None:
    events = [
        _appointment(),
        _submitted(),
        _verdict_ok(eid=3),
        _doctor_2nd(),
        _donor_result(eid=4, prev_analysis_result_id=999),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT


# ── 6. Donor event for surrogate-only is ignored ────────────────────────


def test_donor_event_ignored_for_surrogate_only() -> None:
    events = [
        _appointment(),
        _submitted(),
        _verdict_ok(),
        _donor_result(verdict="ok"),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate",
    )
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_1st"


# ── 7. Donor verdict rejected sets closed_at from the donor event ────────


def test_donor_verdict_rejected_closed_at() -> None:
    donor = _donor_result(
        verdict="rejected",
    )
    events = [_appointment(), _submitted(), _verdict_ok(), donor]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate_donor",
    )
    assert state.closed_at == date(2026, 5, 20)


# ── 8. WAITING_DONOR_VERDICT carries donor_verdict_at ────────────────────


def test_waiting_donor_verdict_at_from_doctor_2nd() -> None:
    ok_event = _ev(
        3,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 2, "verdict": "ok"},
        datetime(2026, 5, 15, 14, 30, tzinfo=UTC),
    )
    events = [
        _appointment(),
        _submitted(),
        ok_event,
        _doctor_2nd(scheduled_date="2026-05-20"),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT
    assert state.donor_verdict_at == date(2026, 5, 20)


# ── 9. New analysis cycle resets donor state ─────────────────────────────


def test_new_analysis_cycle_resets_donor_state() -> None:
    events = [
        _appointment(eid=1),
        _submitted(eid=2),
        _verdict_ok(eid=3),
        _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-01", "is_retake": True},
            datetime(2026, 5, 25, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 26),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.donor_verdict_at is None


# ── 10. Donor verdict preserves submitted_at on parent analysis ──────────


def test_donor_verdict_preserves_submitted_at() -> None:
    events = [
        _appointment(),
        _submitted(),
        _verdict_ok(),
        _donor_result(verdict="ok"),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate_donor",
    )
    assert state.submitted_at == date(2026, 5, 10)


# ── 11. Donor donor_expected_at is stored ────────────────────────────────


def test_donor_expected_at_stored_on_waiting_state() -> None:
    events = [_appointment(), _submitted(), _verdict_ok(), _doctor_2nd()]
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.WAITING_DONOR_VERDICT
    assert state.donor_verdict_at is not None


# ── 12. Rejected then no_show cancel — distinct cycles ───────────────────


def test_rejected_first_verdict_no_donor_state() -> None:
    events = [
        _appointment(),
        _submitted(),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "rejected",
                "full_ru": "Не подходит",
                "full_uz": "Mos kelmaydi",
            },
            datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 17),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.substage == "doctor_1st"


# ── 13. Second donor result after first is consumed → ignored ───────────


def test_second_donor_result_ignored_after_first_consumed() -> None:
    events = [
        _appointment(),
        _submitted(),
        _verdict_ok(eid=3),
        _donor_result(eid=4, prev_analysis_result_id=3, verdict="ok"),
        _donor_result(eid=5, prev_analysis_result_id=3, verdict="rejected"),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 22),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.verdict == "ok"


# ── 14. New cycle after donor OK resets chain so stale donor is ignored ──


def test_new_cycle_after_donor_resets_chain() -> None:
    events = [
        _appointment(eid=1),
        _submitted(eid=2),
        _verdict_ok(eid=3),
        _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "analysis",
                "appointment_date": "2026-06-01",
                "is_retake": True,
            },
            datetime(2026, 5, 25, 10, tzinfo=UTC),
        ),
        _donor_result(eid=6, prev_analysis_result_id=3, verdict="ok"),
    ]
    state = compute_track_b(
        events,
        now=date(2026, 5, 26),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.substage == "appointment"
