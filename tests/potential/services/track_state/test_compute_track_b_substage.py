"""Phase S14 Task 3.3 — substage discriminator on Track B (Rule 10).

The fold populates `AnalysisTrackState.substage` so the renderer can pick the
correct icon/label per stage:

    ANALYSIS_ACTIVE  + appointment        → 🧪 Анализы
    ANALYSIS_ACTIVE  + doctor_1st_waiting → 🥼 1-й врач
    TREATMENT_ACTIVE                      → 🤒 Лечение      (substage=None)
    CLOSED_SUCCESS   + doctor_1st         → ✅ 1-й врач
    CLOSED_NEGATIVE  + appointment        → ❌ Анализы (no_show)
    CLOSED_NEGATIVE  + doctor_1st         → ❌ 1-й врач (verdict=rejected)
    CLOSED_NEGATIVE  + treatment          → ❌ Лечение (not_treated)

S15 will add donor_2nd_waiting / doctor_2nd substages — out of scope here.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode, TrackStateKind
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


# ─────────────────────────────────────────────────────────────────────────
# EMPTY
# ─────────────────────────────────────────────────────────────────────────


def test_empty_substage_none() -> None:
    state = compute_track_b([], now=date(2026, 5, 4))
    assert state.kind == TrackStateKind.EMPTY
    assert state.substage is None


# ─────────────────────────────────────────────────────────────────────────
# ANALYSIS_ACTIVE: appointment substage
# ─────────────────────────────────────────────────────────────────────────


def test_analysis_appointed_substage_appointment() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-10"},
        datetime(2026, 5, 4, 14, tzinfo=UTC),
    )
    state = compute_track_b([e], now=date(2026, 5, 4))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.substage == "appointment"


def test_analysis_appointed_overdue_keeps_substage_appointment() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01"},
        datetime(2026, 4, 25, 14, tzinfo=UTC),
    )
    state = compute_track_b([e], now=date(2026, 5, 5))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.substage == "appointment"
    assert state.overdue_days == 4


def test_analysis_appointment_extended_keeps_substage_appointment() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-22"},
        datetime(2026, 4, 18, 10, tzinfo=UTC),
    )
    ext = _ev(
        8,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 7, "new_appointment_date": "2026-04-25"},
        datetime(2026, 4, 18, 11, tzinfo=UTC),
    )
    state = compute_track_b([a, ext], now=date(2026, 4, 18))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.substage == "appointment"
    assert state.extension_count == 1


# ─────────────────────────────────────────────────────────────────────────
# ANALYSIS_ACTIVE: doctor_1st_waiting substage (post-submit, pre-verdict)
# ─────────────────────────────────────────────────────────────────────────


def test_analysis_submitted_transitions_substage_to_doctor_1st_waiting() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-10"},
        datetime(2026, 5, 4, 14, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-05-10"},
        datetime(2026, 5, 10, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s], now=date(2026, 5, 12))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.substage == "doctor_1st_waiting"
    assert state.submitted_at == date(2026, 5, 10)


# ─────────────────────────────────────────────────────────────────────────
# TREATMENT_ACTIVE: substage None (no per-stage discriminator)
# ─────────────────────────────────────────────────────────────────────────


def test_analysis_result_treatment_transitions_to_treatment_active_no_substage() -> (
    None
):
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-10"},
        datetime(2026, 5, 4, 14, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-05-10"},
        datetime(2026, 5, 10, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 8, "verdict": "treatment_needed"},
        datetime(2026, 5, 18, 14, tzinfo=UTC),
    )
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-06-14",
            "short_ru": "Хламидиоз",
            "short_uz": "Xlamidioz",
            "full_ru": "Антибиотики 14 дней.",
            "full_uz": "Antibiotik 14 kun.",
        },
        datetime(2026, 5, 18, 14, 1, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r, t], now=date(2026, 5, 25))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.substage is None
    assert state.treatment_end_date == date(2026, 6, 14)


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_SUCCESS: doctor_1st substage
# ─────────────────────────────────────────────────────────────────────────


def test_analysis_result_ok_transitions_to_closed_success_doctor_1st() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-10"},
        datetime(2026, 5, 4, 14, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-05-10"},
        datetime(2026, 5, 10, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 8, "verdict": "ok"},
        datetime(2026, 5, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r], now=date(2026, 5, 20))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_1st"
    assert state.closed_at == date(2026, 5, 18)


def test_retake_after_treatment_closed_success_substage_doctor_1st() -> None:
    """Treatment failed → retake scheduled → submitted → verdict ok.

    Final state must be CLOSED_SUCCESS substage=doctor_1st (not treatment-closed).
    """
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-20"},
        datetime(2026, 4, 14, 10, tzinfo=UTC),
    )
    s1 = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-20"},
        datetime(2026, 4, 20, 14, tzinfo=UTC),
    )
    r1 = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 8, "verdict": "treatment_needed"},
        datetime(2026, 4, 22, 10, tzinfo=UTC),
    )
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-05-02",
            "short_ru": "Лечится",
            "short_uz": "Davolanmoqda",
        },
        datetime(2026, 4, 22, 10, 1, tzinfo=UTC),
    )
    a2 = _ev(
        11,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-15", "is_retake": True},
        datetime(2026, 5, 2, 14, tzinfo=UTC),
    )
    s2 = _ev(
        12,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 11, "submitted_at": "2026-05-15"},
        datetime(2026, 5, 15, 14, tzinfo=UTC),
    )
    r2 = _ev(
        13,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 12, "verdict": "ok"},
        datetime(2026, 5, 22, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s1, r1, t, a2, s2, r2], now=date(2026, 5, 23))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_1st"


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE: appointment substage (no_show)
# ─────────────────────────────────────────────────────────────────────────


def test_no_show_closed_negative_substage_appointment() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-22"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    c = _ev(
        8,
        EventType.ACTION_CANCELLED,
        {
            "reason_code": ReasonCode.NO_SHOW.value,
            "short_ru": "Не пришла",
            "short_uz": "Kelmadi",
        },
        datetime(2026, 4, 23, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, c], now=date(2026, 4, 24))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.substage == "appointment"
    assert state.appointment_date == date(2026, 4, 22)


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE: doctor_1st substage (verdict=rejected)
# ─────────────────────────────────────────────────────────────────────────


def test_analysis_result_rejected_closed_negative_substage_doctor_1st() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-10"},
        datetime(2026, 5, 4, 14, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-05-10"},
        datetime(2026, 5, 10, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 8,
            "verdict": "rejected",
            "short_ru": "Бесплодие",
            "short_uz": "Bepushtlik",
            "full_ru": "Доктор сказал бесплодие 2 степени.",
            "full_uz": "Shifokor 2-darajali bepushtlik dedi.",
        },
        datetime(2026, 5, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r], now=date(2026, 5, 20))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.substage == "doctor_1st"
    assert state.closed_at == date(2026, 5, 18)


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE: treatment substage (treatment_failed)
# ─────────────────────────────────────────────────────────────────────────


def test_treatment_cancelled_closed_negative_substage_treatment() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-20"},
        datetime(2026, 4, 14, 10, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-20"},
        datetime(2026, 4, 20, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 8, "verdict": "treatment_needed"},
        datetime(2026, 4, 22, 10, tzinfo=UTC),
    )
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-05-02",
            "short_ru": "Лечится",
            "short_uz": "Davolanmoqda",
        },
        datetime(2026, 4, 22, 10, 1, tzinfo=UTC),
    )
    c = _ev(
        11,
        EventType.ACTION_CANCELLED,
        {
            "reason_code": ReasonCode.NOT_TREATED.value,
            "short_ru": "Бросила",
            "short_uz": "Tashladi",
        },
        datetime(2026, 4, 25, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r, t, c], now=date(2026, 4, 26))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.substage == "treatment"
    assert state.treatment_end_date == date(2026, 5, 2)


# ─────────────────────────────────────────────────────────────────────────
# Cycle reset: starting a new analysis cycle clears prior substage
# ─────────────────────────────────────────────────────────────────────────


def test_new_analysis_cycle_after_closed_resets_substage() -> None:
    """After CLOSED_NEGATIVE, a fresh ACTION_SCHEDULED(kind=analysis) returns to
    substage=appointment.
    """
    a1 = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-22"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    c = _ev(
        8,
        EventType.ACTION_CANCELLED,
        {"reason_code": ReasonCode.NO_SHOW.value, "short_ru": "x", "short_uz": "x"},
        datetime(2026, 4, 23, 14, tzinfo=UTC),
    )
    a2 = _ev(
        9,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-10"},
        datetime(2026, 4, 25, 10, tzinfo=UTC),
    )
    state = compute_track_b([a1, c, a2], now=date(2026, 5, 4))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.substage == "appointment"
