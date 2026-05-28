"""Full coverage for compute_track_b (S5)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import (
    EventType,
    ReasonCode,
    TrackBStageKind,
    TrackStateKind,
)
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


# ===== Scenario tests (main-card.md 11 active + 4 closed states) =====


def test_empty_events_returns_empty() -> None:
    state = compute_track_b([], now=date(2026, 4, 22))
    assert state.kind == TrackStateKind.EMPTY


def test_only_non_track_b_events_returns_empty() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([e], now=date(2026, 4, 22))
    assert state.kind == TrackStateKind.EMPTY


def test_analysis_appointed_in_time() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-25", "is_retake": False},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([e], now=date(2026, 4, 22))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.appointment_date == date(2026, 4, 25)
    assert state.appointment_event_id == 7
    assert state.is_retake is False
    assert state.overdue_days == 0
    assert state.submitted_at is None


def test_analysis_appointed_overdue() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-15", "is_retake": False},
        datetime(2026, 4, 10, 14, tzinfo=UTC),
    )
    state = compute_track_b([e], now=date(2026, 4, 20))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.overdue_days == 5
    assert state.submitted_at is None


def test_analysis_reschedule_chain() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-22", "is_retake": False},
        datetime(2026, 4, 18, 10, tzinfo=UTC),
    )
    e1 = _ev(
        8,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 7, "new_appointment_date": "2026-04-23"},
        datetime(2026, 4, 18, 11, tzinfo=UTC),
    )
    e2 = _ev(
        9,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 8, "new_appointment_date": "2026-04-24"},
        datetime(2026, 4, 18, 12, tzinfo=UTC),
    )
    e3 = _ev(
        10,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 9, "new_appointment_date": "2026-04-25"},
        datetime(2026, 4, 18, 13, tzinfo=UTC),
    )
    state = compute_track_b([a, e1, e2, e3], now=date(2026, 4, 18))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.extension_count == 3
    assert state.appointment_date == date(2026, 4, 25)


def test_analysis_submitted_wait_result() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-18"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s], now=date(2026, 4, 19))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "appointment"
    assert state.submitted_at == date(2026, 4, 18)
    assert state.submitted_event_id == 8
    assert state.closed_at == date(2026, 4, 18)
    assert state.closed_event_id == 8


def test_analysis_submitted_overdue_result() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-18"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s], now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "appointment"


def test_analysis_no_show_closes_negative() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    c = _ev(
        8,
        EventType.ACTION_CANCELLED,
        {
            "previous_event_id": 7,
            "reason_code": ReasonCode.NO_SHOW.value,
            "full_ru": "не отвечает",
            "full_uz": "javob bermayapti",
        },
        datetime(2026, 4, 18, 16, tzinfo=UTC),
    )
    state = compute_track_b([a, c], now=date(2026, 4, 19))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == ReasonCode.NO_SHOW.value
    assert state.closed_reason_ru == "не отвечает"
    assert state.closed_reason_uz == "javob bermayapti"
    assert state.appointment_date == date(2026, 4, 18)


def test_analysis_verdict_ok_closes_success() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-18"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 8, "verdict": "ok"},
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r], now=date(2026, 4, 22))
    assert state.kind is TrackStateKind.CLOSED_SUCCESS
    assert state.verdict == "ok"
    assert state.submitted_at == date(2026, 4, 18)


def test_analysis_verdict_rejected_closes_negative() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-18"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 8,
            "verdict": "rejected",
            "full_ru": "бесплодие 2 степени",
            "full_uz": "bepushtlik 2-darajasi",
        },
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r], now=date(2026, 4, 22))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.verdict == "rejected"
    assert state.closed_reason_code == ReasonCode.DOCTOR_REJECT.value
    assert state.closed_reason_ru == "бесплодие 2 степени"
    assert state.closed_reason_uz == "bepushtlik 2-darajasi"


def test_analysis_verdict_treatment_transitions_to_treatment_active() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-18"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 8,
            "verdict": "treatment_needed",
            "full_ru": "гонорея",
            "full_uz": "gonoreya",
        },
        datetime(2026, 4, 21, 10, 0, tzinfo=UTC),
    )
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "гонорея, 2 недели антибиотиков",
            "full_uz": "gonoreya, 2 hafta antibiotik",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, 1, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r, t], now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 5, 2)
    assert state.treatment_description_ru == "гонорея, 2 недели антибиотиков"
    assert state.treatment_description_uz == "gonoreya, 2 hafta antibiotik"
    assert state.treatment_event_id == 10


def test_treatment_in_time() -> None:
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "лечение",
            "full_uz": "davolash",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    state = compute_track_b([t], now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 5, 2)
    assert state.overdue_days == 0


def test_treatment_overdue() -> None:
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "лечение",
            "full_uz": "davolash",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    state = compute_track_b([t], now=date(2026, 5, 5))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.overdue_days == 3


def test_treatment_prolong() -> None:
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "лечение",
            "full_uz": "davolash",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    e1 = _ev(
        11,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 10,
            "new_end_date": "2026-05-15",
            "full_ru": "ещё неделя",
            "full_uz": "yana 1 hafta",
        },
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    state = compute_track_b([t, e1], now=date(2026, 5, 5))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_extension_count == 1
    assert state.treatment_end_date == date(2026, 5, 15)
    assert "ещё неделя" in state.treatment_description_ru
    assert "yana 1 hafta" in state.treatment_description_uz


def test_compute_track_b_carries_full_text_from_treatment_active() -> None:
    """S13 sub-scope A — TREATMENT_ACTIVE state carries full_ru/full_uz from payload."""
    t = _ev(
        50,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "Антибиотики азитромицин + доксициклин 14 дней.",
            "full_uz": "Antibiotiklar azitromitsin + doksitsiklin 14 kun.",
            "end_date": "2026-06-14",
        },
        datetime(2026, 5, 31, 10, tzinfo=UTC),
    )
    state = compute_track_b([t], now=date(2026, 5, 31))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.full_ru == "Антибиотики азитромицин + доксициклин 14 дней."
    assert state.full_uz == "Antibiotiklar azitromitsin + doksitsiklin 14 kun."


def test_compute_track_b_carries_full_text_from_verdict_rejected() -> None:
    """S13 sub-scope A — verdict_rejected closed-state carries full_ru/full_uz."""
    a = _ev(
        60,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-22"},
        datetime(2026, 4, 18, 10, tzinfo=UTC),
    )
    s = _ev(
        61,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 60, "submitted_at": "2026-04-22"},
        datetime(2026, 4, 22, 14, tzinfo=UTC),
    )
    r = _ev(
        62,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 60,
            "verdict": "rejected",
            "full_ru": "Поликистоз яичников и ИМТ 36.",
            "full_uz": "Tuxumdon polikistozi va BMI 36.",
        },
        datetime(2026, 4, 24, 10, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r], now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.full_ru == "Поликистоз яичников и ИМТ 36."
    assert state.full_uz == "Tuxumdon polikistozi va BMI 36."


def test_compute_track_b_full_ru_overwrites_on_treatment_extended() -> None:
    """S55: action_extended overwrites full_ru/uz — latest extension wins."""
    t = _ev(
        80,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "База",
            "full_uz": "Asos",
            "end_date": "2026-05-10",
        },
        datetime(2026, 4, 30, 10, tzinfo=UTC),
    )
    e1 = _ev(
        81,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 80,
            "new_end_date": "2026-05-17",
            "full_ru": "Добавили витамин",
            "full_uz": "Vitamin qo'shildi",
        },
        datetime(2026, 5, 9, 10, tzinfo=UTC),
    )
    state = compute_track_b([t, e1], now=date(2026, 5, 10))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.full_ru == "Добавили витамин"
    assert "База" not in state.full_ru


def test_compute_track_b_overwrites_full_text_on_treatment_extended() -> None:
    """S55: action_extended overwrites full_ru/uz — no concatenation."""
    t = _ev(
        70,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "Базовый курс на 10 дней.",
            "full_uz": "Asosiy 10 kunlik kurs.",
            "end_date": "2026-05-10",
        },
        datetime(2026, 4, 30, 10, tzinfo=UTC),
    )
    e1 = _ev(
        71,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 70,
            "new_end_date": "2026-05-17",
            "full_ru": "Врач добавил витамин Д ещё на неделю.",
            "full_uz": "Shifokor yana bir haftaga vitamin D qo'shdi.",
        },
        datetime(2026, 5, 9, 10, tzinfo=UTC),
    )
    state = compute_track_b([t, e1], now=date(2026, 5, 10))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.full_ru == "Врач добавил витамин Д ещё на неделю."
    assert state.full_uz == "Shifokor yana bir haftaga vitamin D qo'shdi."
    assert "Базовый курс" not in state.full_ru


def test_treatment_cancel_not_treated_closes_negative() -> None:
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "лечение",
            "full_uz": "davolash",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    c = _ev(
        11,
        EventType.ACTION_CANCELLED,
        {
            "previous_event_id": 10,
            "reason_code": ReasonCode.NOT_TREATED.value,
            "full_ru": "не пошла в аптеку",
            "full_uz": "dorixonaga bormagan",
        },
        datetime(2026, 5, 3, 14, tzinfo=UTC),
    )
    state = compute_track_b([t, c], now=date(2026, 5, 5))
    assert state.kind is TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == ReasonCode.NOT_TREATED.value
    assert state.closed_reason_ru == "не пошла в аптеку"


def test_retake_after_treatment() -> None:
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "лечение",
            "full_uz": "davolash",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    r2 = _ev(
        11,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "analysis",
            "appointment_date": "2026-05-05",
            "is_retake": True,
            "previous_treatment_event_id": 10,
        },
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    state = compute_track_b([t, r2], now=date(2026, 5, 4))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.is_retake is True
    assert state.appointment_date == date(2026, 5, 5)
    assert state.extension_count == 0


def test_new_analyses_cycle_after_closed_treatment_resets_counters() -> None:
    """PM-S5-7: every fresh ACTION_SCHEDULED(kind=analysis) MUST reset counters."""
    t = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "первое лечение",
            "full_uz": "birinchi davolash",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, tzinfo=UTC),
    )
    e1 = _ev(
        11,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 10,
            "new_end_date": "2026-05-15",
            "full_ru": "продление 1",
            "full_uz": "uzaytirish 1",
        },
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    e2 = _ev(
        12,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 11,
            "new_end_date": "2026-05-20",
            "full_ru": "продление 2",
            "full_uz": "uzaytirish 2",
        },
        datetime(2026, 5, 5, 10, tzinfo=UTC),
    )
    c = _ev(
        13,
        EventType.ACTION_CANCELLED,
        {
            "previous_event_id": 12,
            "reason_code": ReasonCode.NOT_TREATED.value,
            "full_ru": "сорвалась",
            "full_uz": "tushib qoldi",
        },
        datetime(2026, 5, 6, 10, tzinfo=UTC),
    )
    fresh = _ev(
        14,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-06-01", "is_retake": False},
        datetime(2026, 5, 25, 10, tzinfo=UTC),
    )
    state = compute_track_b([t, e1, e2, c, fresh], now=date(2026, 5, 28))
    assert state.kind is TrackStateKind.ANALYSIS_ACTIVE
    assert state.is_retake is False
    assert state.extension_count == 0
    assert state.treatment_extension_count == 0
    assert state.treatment_description_ru == ""
    assert state.treatment_description_uz == ""
    assert state.treatment_end_date is None


def test_action_extended_on_period_waiting_ignored_for_track_b() -> None:
    """Track A's ACTION_EXTENDED MUST NOT be folded into Track B state."""
    period = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    period_ext = _ev(
        8,
        EventType.ACTION_EXTENDED,
        {"previous_event_id": 7, "new_expected_date": "2026-04-28"},
        datetime(2026, 4, 25, 10, tzinfo=UTC),
    )
    state = compute_track_b([period, period_ext], now=date(2026, 4, 26))
    assert state.kind == TrackStateKind.EMPTY


def test_fold_ignores_unknown_kinds() -> None:
    other = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "other", "full_ru": "x", "end_date": "2026-04-30"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([other], now=date(2026, 4, 22))
    assert state.kind == TrackStateKind.EMPTY


def test_submitted_event_id_is_set() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    s = _ev(
        42,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-18"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, s], now=date(2026, 4, 19))
    assert state.submitted_event_id == 42


def test_treatment_event_id_is_set() -> None:
    a = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-18", "is_retake": False},
        datetime(2026, 4, 15, 10, tzinfo=UTC),
    )
    s = _ev(
        8,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 7, "submitted_at": "2026-04-18"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    r = _ev(
        9,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 8,
            "verdict": "treatment_needed",
            "full_ru": "x",
            "full_uz": "x",
        },
        datetime(2026, 4, 21, 10, 0, tzinfo=UTC),
    )
    t = _ev(
        99,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "full_ru": "x",
            "full_uz": "x",
            "end_date": "2026-05-02",
        },
        datetime(2026, 4, 21, 10, 1, tzinfo=UTC),
    )
    state = compute_track_b([a, s, r, t], now=date(2026, 4, 25))
    assert state.treatment_event_id == 99


# ===== Hypothesis property tests =====

_VALID_KINDS = frozenset(
    {
        TrackStateKind.EMPTY,
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    },
)


@st.composite
def _analysis_scheduled(draw: st.DrawFn) -> CandidateEvent:
    eid = draw(st.integers(min_value=1, max_value=10_000))
    when = draw(
        st.datetimes(
            min_value=datetime(2026, 1, 1),
            max_value=datetime(2026, 12, 31),
            timezones=st.just(UTC),
        ),
    )
    appointment = draw(
        st.dates(min_value=date(2026, 1, 1), max_value=date(2026, 12, 31)),
    )
    is_retake = draw(st.booleans())
    return _ev(
        eid,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "analysis",
            "appointment_date": appointment.isoformat(),
            "is_retake": is_retake,
        },
        when,
    )


@settings(max_examples=50, deadline=None)
@given(events=st.lists(_analysis_scheduled(), min_size=0, max_size=8))
def test_compute_track_b_kind_in_valid_subset(events: list[CandidateEvent]) -> None:
    sorted_events = sorted(events, key=lambda e: (e.created_at, e.id))
    state = compute_track_b(sorted_events, now=date(2026, 4, 22))
    assert state.kind in _VALID_KINDS


@settings(max_examples=50, deadline=None)
@given(events=st.lists(_analysis_scheduled(), min_size=0, max_size=8))
def test_compute_track_b_deterministic_on_replay(events: list[CandidateEvent]) -> None:
    sorted_events = sorted(events, key=lambda e: (e.created_at, e.id))
    a = compute_track_b(sorted_events, now=date(2026, 4, 22))
    b = compute_track_b(sorted_events, now=date(2026, 4, 22))
    assert a == b


@settings(max_examples=50, deadline=None)
@given(events=st.lists(_analysis_scheduled(), min_size=0, max_size=8))
def test_overdue_days_and_treatment_extension_count_non_negative(
    events: list[CandidateEvent],
) -> None:
    sorted_events = sorted(events, key=lambda e: (e.created_at, e.id))
    state = compute_track_b(sorted_events, now=date(2026, 4, 22))
    assert state.overdue_days >= 0
    assert state.extension_count >= 0
    assert state.treatment_extension_count >= 0
    assert state.days_since_submit >= 0


@settings(max_examples=30, deadline=None)
@given(events=st.lists(_analysis_scheduled(), min_size=1, max_size=5))
def test_presence_invariant_any_analysis_scheduled_means_not_empty(
    events: list[CandidateEvent],
) -> None:
    sorted_events = sorted(events, key=lambda e: (e.created_at, e.id))
    state = compute_track_b(sorted_events, now=date(2026, 4, 22))
    # At least one analysis_scheduled was passed -> not EMPTY.
    assert state.kind is not TrackStateKind.EMPTY


# PM-S5-10: arbitrary retake-depth sequences must terminate in valid kind.
@st.composite
def _retake_chain(draw: st.DrawFn) -> list[CandidateEvent]:
    depth = draw(st.integers(min_value=1, max_value=5))
    events: list[CandidateEvent] = []
    eid = 1
    base = datetime(2026, 1, 1, tzinfo=UTC)
    prev_treatment_event_id: int | None = None
    for cycle in range(depth):
        a = _ev(
            eid,
            EventType.ACTION_SCHEDULED,
            (
                {
                    "kind": "analysis",
                    "appointment_date": "2026-04-18",
                    "is_retake": True,
                    "previous_treatment_event_id": prev_treatment_event_id,
                }
                if prev_treatment_event_id is not None
                else {
                    "kind": "analysis",
                    "appointment_date": "2026-04-18",
                    "is_retake": False,
                }
            ),
            base.replace(month=1 + cycle * 2),
        )
        events.append(a)
        eid += 1
        s = _ev(
            eid,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": eid - 1, "submitted_at": "2026-04-18"},
            base.replace(month=1 + cycle * 2, day=2),
        )
        events.append(s)
        eid += 1
        r = _ev(
            eid,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": eid - 1,
                "verdict": "treatment_needed",
                "full_ru": "лечение",
                "full_uz": "davolash",
            },
            base.replace(month=1 + cycle * 2, day=3),
        )
        events.append(r)
        eid += 1
        t = _ev(
            eid,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "full_ru": "x",
                "full_uz": "x",
                "end_date": "2026-04-30",
            },
            base.replace(month=1 + cycle * 2, day=4),
        )
        events.append(t)
        prev_treatment_event_id = eid
        eid += 1
    return events


@settings(max_examples=20, deadline=None)
@given(events=_retake_chain())
def test_retake_depth_property(events: list[CandidateEvent]) -> None:
    sorted_events = sorted(events, key=lambda e: (e.created_at, e.id))
    state = compute_track_b(sorted_events, now=date(2026, 12, 31))
    # Folder always returns a valid kind, never raises.
    assert state.kind in _VALID_KINDS


# ===== Monotonicity properties (skill review test-quality) =====


@settings(max_examples=30, deadline=None)
@given(
    initial_appointment=st.dates(
        min_value=date(2026, 4, 1),
        max_value=date(2026, 4, 30),
    ),
    extension_dates=st.lists(
        st.dates(min_value=date(2026, 5, 1), max_value=date(2026, 5, 31)),
        min_size=0,
        max_size=5,
    ),
)
def test_extension_count_monotonic_within_cycle(
    initial_appointment: date,
    extension_dates: list[date],
) -> None:
    a = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "analysis",
            "appointment_date": initial_appointment.isoformat(),
            "is_retake": False,
        },
        datetime(2026, 4, 1, tzinfo=UTC),
    )
    extensions = [
        _ev(
            i + 2,
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": i + 1,
                "new_appointment_date": d.isoformat(),
            },
            datetime(2026, 4, 1, hour=i + 1, tzinfo=UTC),
        )
        for i, d in enumerate(extension_dates)
    ]
    state = compute_track_b([a, *extensions], now=date(2026, 4, 22))
    if extension_dates:
        assert state.extension_count == len(extension_dates)
    else:
        assert state.extension_count == 0


# ===== Phase S20a: appointment_date preservation =====


def test_treatment_active_carries_appointment_date() -> None:
    appt = date(2026, 4, 20)
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": appt.isoformat()},
            datetime(2026, 4, 15, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-04-25"},
            datetime(2026, 4, 25, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 4, 26, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-05-10",
                "full_ru": "Антибиотики",
                "full_uz": "Antibiotiklar",
            },
            datetime(2026, 4, 26, 1, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 4, 28))
    assert state.kind == TrackStateKind.TREATMENT_ACTIVE
    assert state.appointment_date == appt


def test_closed_success_doctor_1st_carries_appointment_date() -> None:
    appt = date(2026, 4, 20)
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": appt.isoformat()},
            datetime(2026, 4, 15, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-04-25"},
            datetime(2026, 4, 25, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "ok"},
            datetime(2026, 4, 28, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 4, 28))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.appointment_date == appt


def test_closed_negative_doctor_1st_carries_appointment_date() -> None:
    appt = date(2026, 4, 20)
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": appt.isoformat()},
            datetime(2026, 4, 15, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-04-25"},
            datetime(2026, 4, 25, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {
                "previous_event_id": 2,
                "verdict": "rejected",
                "full_ru": "отказ",
                "full_uz": "rad",
            },
            datetime(2026, 4, 28, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 4, 28))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.appointment_date == appt


def test_closed_negative_treatment_carries_appointment_date() -> None:
    appt = date(2026, 4, 20)
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": appt.isoformat()},
            datetime(2026, 4, 15, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-04-25"},
            datetime(2026, 4, 25, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "treatment_needed"},
            datetime(2026, 4, 26, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "treatment",
                "end_date": "2026-05-10",
                "full_ru": "x",
                "full_uz": "x",
            },
            datetime(2026, 4, 26, 1, tzinfo=UTC),
        ),
        _ev(
            5,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 4,
                "reason_code": "not_treated",
                "full_ru": "отказ",
                "full_uz": "rad",
            },
            datetime(2026, 5, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(events, now=date(2026, 5, 10))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.appointment_date == appt


def test_waiting_donor_verdict_carries_appointment_date() -> None:
    appt = date(2026, 4, 20)
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": appt.isoformat()},
            datetime(2026, 4, 15, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-04-25"},
            datetime(2026, 4, 25, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "ok"},
            datetime(2026, 4, 28, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-05-10"},
            datetime(2026, 4, 29, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 4, 30), program_type="surrogate_donor"
    )
    assert state.kind == TrackStateKind.WAITING_DONOR_VERDICT
    assert state.appointment_date == appt


def test_closed_success_doctor_2nd_ok_carries_appointment_date() -> None:
    appt = date(2026, 4, 20)
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": appt.isoformat()},
            datetime(2026, 4, 15, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-04-25"},
            datetime(2026, 4, 25, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "ok"},
            datetime(2026, 4, 28, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ANALYSIS_DONOR_RESULT,
            {"previous_event_id": 3, "verdict": "ok"},
            datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 2), program_type="surrogate_donor"
    )
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_2nd"
    assert state.appointment_date == appt


def test_closed_success_doctor_2nd_rejected_carries_appointment_date() -> None:
    appt = date(2026, 4, 20)
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": appt.isoformat()},
            datetime(2026, 4, 15, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ANALYSIS_SUBMITTED,
            {"previous_event_id": 1, "submitted_at": "2026-04-25"},
            datetime(2026, 4, 25, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "ok"},
            datetime(2026, 4, 28, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ANALYSIS_DONOR_RESULT,
            {
                "previous_event_id": 3,
                "verdict": "rejected",
                "full_ru": "r",
                "full_uz": "r",
            },
            datetime(2026, 5, 2, tzinfo=UTC),
        ),
    ]
    state = compute_track_b(
        events, now=date(2026, 5, 2), program_type="surrogate_donor"
    )
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "doctor_2nd"
    assert state.appointment_date == appt


# ===== Phase S42: Bug 11 — doctor_1st/doctor_2nd chain tracking =====


def test_doctor_1st_scheduled_enables_verdict_processing() -> None:
    """Bug 11: doctor_1st/doctor_2nd events must join analysis_chain_ids."""
    a = _ev(
        500,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
        datetime(2026, 4, 28, 10, tzinfo=UTC),
    )
    s = _ev(
        501,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 500, "submitted_at": "2026-05-01"},
        datetime(2026, 5, 1, 14, tzinfo=UTC),
    )
    d1 = _ev(
        502,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_1st", "appointment_date": "2026-05-05"},
        datetime(2026, 5, 2, 10, tzinfo=UTC),
    )
    result_ok = _ev(
        503,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 502, "verdict": "ok"},
        datetime(2026, 5, 5, 10, tzinfo=UTC),
    )
    state = compute_track_b([a, s, d1, result_ok], now=date(2026, 5, 6))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.verdict == "ok"
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS


def test_doctor_1st_rejected_closes_negative() -> None:
    """Bug 11: doctor rejection via doctor_1st event chain."""
    a = _ev(
        500,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
        datetime(2026, 4, 28, 10, tzinfo=UTC),
    )
    s = _ev(
        501,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 500, "submitted_at": "2026-05-01"},
        datetime(2026, 5, 1, 14, tzinfo=UTC),
    )
    d1 = _ev(
        502,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_1st", "appointment_date": "2026-05-05"},
        datetime(2026, 5, 2, 10, tzinfo=UTC),
    )
    result_rejected = _ev(
        503,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 502,
            "verdict": "rejected",
            "full_ru": "Камни в почках",
            "full_uz": "Buyrakda tosh",
        },
        datetime(2026, 5, 5, 10, tzinfo=UTC),
    )
    state = compute_track_b([a, s, d1, result_rejected], now=date(2026, 5, 6))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.verdict == "rejected"
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_NEGATIVE
    assert state.closed_reason_ru == "Камни в почках"
    assert state.full_ru == "Камни в почках"


# ===== Phase S42: Bug 1 — treatment_completed =====


def test_treatment_completed_closes_treatment_kind() -> None:
    """Bug 1: treatment_completed must set _treatment_kind = CLOSED_SUCCESS."""
    a = _ev(
        500,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
        datetime(2026, 4, 28, 10, tzinfo=UTC),
    )
    s = _ev(
        501,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 500, "submitted_at": "2026-05-01"},
        datetime(2026, 5, 1, 14, tzinfo=UTC),
    )
    d1 = _ev(
        502,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_1st", "appointment_date": "2026-05-05"},
        datetime(2026, 5, 2, 10, tzinfo=UTC),
    )
    result_tn = _ev(
        503,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 502, "verdict": "treatment_needed"},
        datetime(2026, 5, 5, 10, tzinfo=UTC),
    )
    treatment = _ev(
        504,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-06-01",
            "full_ru": "Высокий ТТГ",
            "full_uz": "Yuqori TTG",
        },
        datetime(2026, 5, 5, 11, tzinfo=UTC),
    )
    completed = _ev(
        505,
        EventType.ACTION_CANCELLED,
        {"reason_code": ReasonCode.TREATMENT_COMPLETED.value},
        datetime(2026, 6, 1, 10, tzinfo=UTC),
    )
    state = compute_track_b(
        [a, s, d1, result_tn, treatment, completed],
        now=date(2026, 6, 2),
    )
    assert state.treatment_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.substage == "treatment_closed"


def test_treatment_completed_then_retake_has_correct_kinds() -> None:
    """Bug 1 secondary: after treatment_completed, new analysis has correct kinds."""
    a = _ev(
        500,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
        datetime(2026, 4, 28, 10, tzinfo=UTC),
    )
    s = _ev(
        501,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 500, "submitted_at": "2026-05-01"},
        datetime(2026, 5, 1, 14, tzinfo=UTC),
    )
    d1 = _ev(
        502,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_1st", "appointment_date": "2026-05-05"},
        datetime(2026, 5, 2, 10, tzinfo=UTC),
    )
    result_tn = _ev(
        503,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 502, "verdict": "treatment_needed"},
        datetime(2026, 5, 5, 10, tzinfo=UTC),
    )
    treatment = _ev(
        504,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-06-01",
            "full_ru": "Высокий ТТГ",
            "full_uz": "Yuqori TTG",
        },
        datetime(2026, 5, 5, 11, tzinfo=UTC),
    )
    completed = _ev(
        505,
        EventType.ACTION_CANCELLED,
        {"reason_code": ReasonCode.TREATMENT_COMPLETED.value},
        datetime(2026, 6, 1, 10, tzinfo=UTC),
    )
    retake = _ev(
        506,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-06-15", "is_retake": True},
        datetime(2026, 6, 2, 10, tzinfo=UTC),
    )
    state = compute_track_b(
        [a, s, d1, result_tn, treatment, completed, retake],
        now=date(2026, 6, 3),
    )
    assert state.kind == TrackStateKind.ANALYSIS_ACTIVE
    assert state.analyses_kind == TrackBStageKind.ACTIVE
    assert state.treatment_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.is_retake is True


# ===== Phase S42: Bug 3 — appointment_event_id preserved through TREATMENT_ACTIVE =====


def test_appointment_event_id_preserved_through_treatment() -> None:
    """Bug 3: TREATMENT_ACTIVE must preserve appointment_event_id from analysis."""
    a = _ev(
        500,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
        datetime(2026, 4, 28, 10, tzinfo=UTC),
    )
    s = _ev(
        501,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 500, "submitted_at": "2026-05-01"},
        datetime(2026, 5, 1, 14, tzinfo=UTC),
    )
    d1 = _ev(
        502,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_1st", "appointment_date": "2026-05-05"},
        datetime(2026, 5, 2, 10, tzinfo=UTC),
    )
    result_tn = _ev(
        503,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 502, "verdict": "treatment_needed"},
        datetime(2026, 5, 5, 10, tzinfo=UTC),
    )
    treatment = _ev(
        504,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-06-01",
            "full_ru": "ТТГ лечение",
            "full_uz": "TTG davolash",
        },
        datetime(2026, 5, 5, 11, tzinfo=UTC),
    )
    state = compute_track_b(
        [a, s, d1, result_tn, treatment],
        now=date(2026, 5, 6),
    )
    assert state.kind == TrackStateKind.TREATMENT_ACTIVE
    assert state.appointment_event_id == 500


# ===== Phase S42: Bug 5 — expandable text through extension → submission =====


def test_analysis_extension_preserves_full_text() -> None:
    """Bug 5 part 1: ACTION_EXTENDED on analysis chain must store full_ru/full_uz."""
    a = _ev(
        500,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
        datetime(2026, 4, 28, 10, tzinfo=UTC),
    )
    ext = _ev(
        501,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 500,
            "new_appointment_date": "2026-05-10",
            "full_ru": "Перенос: болезнь",
            "full_uz": "Ko'chirish: kasallik",
        },
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    state = compute_track_b([a, ext], now=date(2026, 5, 2))
    assert state.full_ru == "Перенос: болезнь"
    assert state.full_uz == "Ko'chirish: kasallik"


def test_analysis_extension_text_preserved_through_submission() -> None:
    """Bug 5 part 2: ANALYSIS_SUBMITTED preserves full_ru/full_uz."""
    a = _ev(
        500,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-01", "is_retake": False},
        datetime(2026, 4, 28, 10, tzinfo=UTC),
    )
    ext = _ev(
        501,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 500,
            "new_appointment_date": "2026-05-10",
            "full_ru": "Перенос: болезнь",
            "full_uz": "Ko'chirish: kasallik",
        },
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    sub = _ev(
        502,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 501, "submitted_at": "2026-05-10"},
        datetime(2026, 5, 10, 14, tzinfo=UTC),
    )
    state = compute_track_b([a, ext, sub], now=date(2026, 5, 11))
    assert state.substage == "appointment"
    assert state.full_ru == "Перенос: болезнь"
    assert state.full_uz == "Ko'chirish: kasallik"


# ===== Bugfix 3: treatment preserved during non-treatment events =====


def _treatment_active_baseline() -> list[CandidateEvent]:
    """Build the minimal event chain: analysis → submitted → doctor ok → treatment."""
    a = _ev(
        1,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-04-10", "is_retake": False},
        datetime(2026, 4, 5, 10, tzinfo=UTC),
    )
    s = _ev(
        2,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 1, "submitted_at": "2026-04-10"},
        datetime(2026, 4, 10, 14, tzinfo=UTC),
    )
    r = _ev(
        3,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 2,
            "verdict": "treatment_needed",
            "full_ru": "g",
            "full_uz": "g",
        },
        datetime(2026, 4, 12, 10, tzinfo=UTC),
    )
    t = _ev(
        4,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "treatment",
            "end_date": "2026-06-01",
            "full_ru": "Лечение",
            "full_uz": "Davolanish",
        },
        datetime(2026, 4, 12, 10, 1, tzinfo=UTC),
    )
    return [a, s, r, t]


def test_treatment_preserved_after_new_analysis_scheduled() -> None:
    base = _treatment_active_baseline()
    new_analysis = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-15", "is_retake": False},
        datetime(2026, 4, 20, 10, tzinfo=UTC),
    )
    state = compute_track_b([*base, new_analysis], now=date(2026, 4, 25))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_treatment_preserved_after_analysis_submitted() -> None:
    base = _treatment_active_baseline()
    new_analysis = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-15", "is_retake": False},
        datetime(2026, 4, 20, 10, tzinfo=UTC),
    )
    submitted = _ev(
        11,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 10, "submitted_at": "2026-05-15"},
        datetime(2026, 5, 15, 14, tzinfo=UTC),
    )
    state = compute_track_b([*base, new_analysis, submitted], now=date(2026, 5, 16))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_treatment_preserved_after_analysis_result_ok() -> None:
    base = _treatment_active_baseline()
    new_a = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-15", "is_retake": False},
        datetime(2026, 4, 20, 10, tzinfo=UTC),
    )
    sub = _ev(
        11,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 10, "submitted_at": "2026-05-15"},
        datetime(2026, 5, 15, 14, tzinfo=UTC),
    )
    result_ok = _ev(
        12,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 11, "verdict": "ok"},
        datetime(2026, 5, 17, 10, tzinfo=UTC),
    )
    state = compute_track_b([*base, new_a, sub, result_ok], now=date(2026, 5, 18))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_treatment_preserved_after_analysis_result_rejected() -> None:
    base = _treatment_active_baseline()
    new_a = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-15", "is_retake": False},
        datetime(2026, 4, 20, 10, tzinfo=UTC),
    )
    sub = _ev(
        11,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 10, "submitted_at": "2026-05-15"},
        datetime(2026, 5, 15, 14, tzinfo=UTC),
    )
    result_rej = _ev(
        12,
        EventType.ANALYSIS_RESULT,
        {
            "previous_event_id": 11,
            "verdict": "rejected",
            "full_ru": "r",
            "full_uz": "r",
        },
        datetime(2026, 5, 17, 10, tzinfo=UTC),
    )
    state = compute_track_b([*base, new_a, sub, result_rej], now=date(2026, 5, 18))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_treatment_preserved_after_no_show() -> None:
    base = _treatment_active_baseline()
    new_a = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-15", "is_retake": False},
        datetime(2026, 4, 20, 10, tzinfo=UTC),
    )
    no_show = _ev(
        11,
        EventType.ACTION_CANCELLED,
        {"reason_code": ReasonCode.NO_SHOW.value, "previous_event_id": 10},
        datetime(2026, 5, 16, 10, tzinfo=UTC),
    )
    state = compute_track_b([*base, new_a, no_show], now=date(2026, 5, 17))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_treatment_preserved_after_analysis_extended() -> None:
    base = _treatment_active_baseline()
    new_a = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-10", "is_retake": False},
        datetime(2026, 4, 20, 10, tzinfo=UTC),
    )
    ext = _ev(
        11,
        EventType.ACTION_EXTENDED,
        {
            "kind": "analysis",
            "previous_event_id": 10,
            "new_appointment_date": "2026-05-20",
        },
        datetime(2026, 5, 10, 10, tzinfo=UTC),
    )
    state = compute_track_b([*base, new_a, ext], now=date(2026, 5, 11))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_treatment_preserved_after_donor_result_ok() -> None:
    base = _treatment_active_baseline()
    d2 = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_2nd", "scheduled_date": "2026-05-20"},
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    donor_ok = _ev(
        11,
        EventType.ANALYSIS_DONOR_RESULT,
        {"previous_event_id": 10, "donor_verdict": "ok"},
        datetime(2026, 5, 20, 10, tzinfo=UTC),
    )
    state = compute_track_b(
        [*base, d2, donor_ok],
        now=date(2026, 5, 21),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_treatment_preserved_after_donor_result_rejected() -> None:
    base = _treatment_active_baseline()
    d2 = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "doctor_2nd", "scheduled_date": "2026-05-20"},
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    donor_rej = _ev(
        11,
        EventType.ANALYSIS_DONOR_RESULT,
        {
            "previous_event_id": 10,
            "donor_verdict": "rejected",
            "full_ru": "r",
            "full_uz": "r",
        },
        datetime(2026, 5, 20, 10, tzinfo=UTC),
    )
    state = compute_track_b(
        [*base, d2, donor_rej],
        now=date(2026, 5, 21),
        program_type="surrogate_donor",
    )
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 6, 1)


def test_per_stage_kinds_update_during_treatment() -> None:
    """Per-stage _kind variables update even when state.kind is preserved."""
    base = _treatment_active_baseline()
    new_a = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {"kind": "analysis", "appointment_date": "2026-05-15", "is_retake": False},
        datetime(2026, 4, 20, 10, tzinfo=UTC),
    )
    sub = _ev(
        11,
        EventType.ANALYSIS_SUBMITTED,
        {"previous_event_id": 10, "submitted_at": "2026-05-15"},
        datetime(2026, 5, 15, 14, tzinfo=UTC),
    )
    result_ok = _ev(
        12,
        EventType.ANALYSIS_RESULT,
        {"previous_event_id": 11, "verdict": "ok"},
        datetime(2026, 5, 17, 10, tzinfo=UTC),
    )
    state = compute_track_b([*base, new_a, sub, result_ok], now=date(2026, 5, 18))
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.doctor_1st_kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.analyses_kind == TrackBStageKind.CLOSED_SUCCESS
