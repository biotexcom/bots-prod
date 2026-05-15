"""Full coverage for compute_track_a (S4)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.period_enums import CokeKind, PeriodKind
from potential.services.track_state.period import compute_track_a

UTC = UTC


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


# ===== Scenario tests (main-card.md 8 states + transitions) =====


def test_empty_when_no_events() -> None:
    state = compute_track_a([], now=date(2026, 4, 25))
    assert state.period_kind == PeriodKind.EMPTY
    assert state.coke_kind == CokeKind.EMPTY


def test_empty_when_only_added_to_pipeline() -> None:
    e = _ev(
        1,
        EventType.ADDED_TO_PIPELINE,
        {"disposition": "wants_program"},
        datetime(2026, 4, 18, 10, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 25))
    assert state.period_kind == PeriodKind.EMPTY
    assert state.coke_kind == CokeKind.EMPTY


def test_waiting_period_in_time() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 18))
    assert state.period_kind == PeriodKind.WAITING
    assert state.coke_kind == CokeKind.EMPTY
    assert state.expected == date(2026, 4, 25)
    assert state.overdue_days == 0
    assert state.extension_count == 0
    assert state.waiting_event_id == 7


def test_waiting_period_overdue() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 28))
    assert state.period_kind == PeriodKind.WAITING
    assert state.overdue_days == 3
    assert state.expected == date(2026, 4, 25)
    assert state.waiting_event_id == 7


def test_waiting_period_extension_count() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            10,
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 7, "new_expected_date": "2026-04-28"},
            datetime(2026, 4, 24, 12, tzinfo=UTC),
        ),
        _ev(
            12,
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 10, "new_expected_date": "2026-05-01"},
            datetime(2026, 4, 27, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 27))
    assert state.period_kind == PeriodKind.WAITING
    assert state.expected == date(2026, 5, 1)
    assert state.extension_count == 2
    assert state.waiting_event_id == 7


def test_coke_active_day_7() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 1))
    assert state.period_kind == PeriodKind.STARTED
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_start == date(2026, 4, 25)
    assert state.coke_day == 7
    assert state.coke_event_id == 9


def test_coke_active_day_21_last() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 15))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_day == 21


def test_coke_active_day_22_overdue_unconfirmed() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 17))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_day == 23


def test_closed_success_full_course() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 15, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 16))
    assert state.coke_kind == CokeKind.FINISHED
    assert state.coke_start == date(2026, 4, 25)
    assert state.closed_at == date(2026, 5, 15)
    assert state.coke_total_days == 21
    assert state.closed_reason_code == "coke_course_finished"


def test_closed_success_partial_course() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            22,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 11, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 12))
    assert state.coke_kind == CokeKind.FINISHED
    assert state.coke_total_days == 17


def test_closed_negative_stopped_coke() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            14,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 9,
                "reason_code": "stopped_coke",
                "short_ru": "pobочки, тошнота",
                "short_uz": "yon ta'sirlar, ko'ngil aynish",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 4, 29, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 30))
    assert state.coke_kind == CokeKind.STOPPED
    assert state.closed_reason_code == "stopped_coke"
    assert state.coke_total_days == 5
    assert state.closed_reason_ru == "pobочки, тошнота"
    assert state.closed_reason_uz == "yon ta'sirlar, ko'ngil aynish"


def test_closed_negative_period_cancelled() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-07-25"},
            datetime(2026, 7, 18, 14, tzinfo=UTC),
        ),
        _ev(
            13,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 7,
                "reason_code": "period_cancelled",
                "short_ru": "ошибка цикла, месячные уже были",
                "short_uz": "siklda xato, oylik allaqachon kelgan",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 7, 27, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 7, 28))
    assert state.period_kind == PeriodKind.CANCELLED
    assert state.closed_reason_code == "period_cancelled"
    assert state.expected == date(2026, 7, 25)
    assert state.closed_at == date(2026, 7, 27)


def test_compute_track_a_carries_full_text_from_period_cancelled_event() -> None:
    events = [
        _ev(
            21,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-15"},
            datetime(2026, 5, 8, 10, tzinfo=UTC),
        ),
        _ev(
            22,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 21,
                "reason_code": "period_cancelled",
                "short_ru": "передумала",
                "short_uz": "fikrini",
                "full_ru": "Сама позвонила, сказала что передумала.",
                "full_uz": "O'zi qo'ng'iroq qildi.",
            },
            datetime(2026, 5, 16, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 16))
    assert state.period_kind == PeriodKind.CANCELLED
    assert state.period_full_ru == "Сама позвонила, сказала что передумала."
    assert state.period_full_uz == "O'zi qo'ng'iroq qildi."


def test_compute_track_a_carries_full_text_from_stopped_coke_event() -> None:
    events = [
        _ev(
            31,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-01"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            32,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 31,
                "reason_code": "stopped_coke",
                "short_ru": "побочки",
                "short_uz": "yon ta'sir",
                "full_ru": "Тошнота и головная боль с третьего дня.",
                "full_uz": "Uchinchi kundan boshlab ko'ngil aynishi.",
            },
            datetime(2026, 5, 5, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 6))
    assert state.coke_kind == CokeKind.STOPPED
    assert state.coke_full_ru == "Тошнота и головная боль с третьего дня."
    assert state.coke_full_uz == "Uchinchi kundan boshlab ko'ngil aynishi."


def test_new_cycle_after_close_returns_to_empty_then_active() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 15, 11, tzinfo=UTC),
        ),
        _ev(
            55,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-25"},
            datetime(2026, 6, 18, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 18))
    assert state.period_kind == PeriodKind.WAITING
    assert state.expected == date(2026, 6, 25)
    assert state.waiting_event_id == 55


def test_ignores_events_from_other_tracks() -> None:
    events = [
        _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-04-22"},
            datetime(2026, 4, 18, 10, tzinfo=UTC),
        ),
        _ev(
            6,
            EventType.ACTION_SCHEDULED,
            {"kind": "other", "end_date": "2026-04-30", "description": "x"},
            datetime(2026, 4, 18, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 22))
    assert state.period_kind == PeriodKind.EMPTY
    assert state.coke_kind == CokeKind.EMPTY


def test_overdue_days_at_boundary_is_zero() -> None:
    e = _ev(
        7,
        EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 25))
    assert state.overdue_days == 0


# ===== Hypothesis property tests =====


_event_kind = st.sampled_from(["period_waiting", "coke_course"])


@st.composite
def _scheduled_event_pair(draw: st.DrawFn) -> CandidateEvent:
    eid = draw(st.integers(min_value=1, max_value=1_000_000))
    kind = draw(_event_kind)
    payload_date = draw(
        st.dates(min_value=date(2025, 1, 1), max_value=date(2027, 12, 31)),
    )
    payload: dict[str, Any] = (
        {"kind": "period_waiting", "expected_date": payload_date.isoformat()}
        if kind == "period_waiting"
        else {"kind": "coke_course", "start_date": payload_date.isoformat()}
    )
    when = draw(
        st.datetimes(
            min_value=datetime(2025, 1, 1),
            max_value=datetime(2028, 1, 1),
            timezones=st.just(UTC),
        ),
    )
    return _ev(eid, EventType.ACTION_SCHEDULED, payload, when)


@settings(max_examples=100)
@given(events=st.lists(_scheduled_event_pair(), max_size=10))
def test_compute_track_a_is_deterministic(events: list[CandidateEvent]) -> None:
    now = date(2026, 4, 25)
    s1 = compute_track_a(events, now=now)
    s2 = compute_track_a(events, now=now)
    assert s1 == s2


@settings(max_examples=50)
@given(events=st.lists(_scheduled_event_pair(), min_size=1, max_size=10))
def test_compute_track_a_kind_in_valid_subset(
    events: list[CandidateEvent],
) -> None:
    now = date(2026, 4, 25)
    state = compute_track_a(events, now=now)
    assert state.period_kind in set(PeriodKind)
    assert state.coke_kind in set(CokeKind)


@settings(max_examples=50)
@given(events=st.lists(_scheduled_event_pair(), max_size=10))
def test_compute_track_a_non_negative_counters(
    events: list[CandidateEvent],
) -> None:
    now = date(2026, 4, 25)
    state = compute_track_a(events, now=now)
    assert state.overdue_days >= 0
    assert state.extension_count >= 0
    assert state.coke_day >= 0
    assert state.coke_total_days >= 0


@settings(max_examples=50)
@given(events=st.lists(_scheduled_event_pair(), min_size=1, max_size=10))
def test_compute_track_a_presence_implies_non_empty(
    events: list[CandidateEvent],
) -> None:
    has_track_a_scheduled = any(
        e.event_type == EventType.ACTION_SCHEDULED
        and e.payload.get("kind") in {"period_waiting", "coke_course"}
        for e in events
    )
    if has_track_a_scheduled:
        state = compute_track_a(events, now=date(2026, 4, 25))
        assert not (
            state.period_kind == PeriodKind.EMPTY and state.coke_kind == CokeKind.EMPTY
        )


# ===== Phase S14 Task 11.1: COKE_EXTENDED starts new cycle =====


def test_coke_extended_resets_cycle() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-20"},
            datetime(2026, 4, 15, 10, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 20, 9, tzinfo=UTC),
        ),
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-20"},
            datetime(2026, 4, 20, 9, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.COKE_EXTENDED,
            {"previous_event_id": 9, "start_date": "2026-05-11"},
            datetime(2026, 5, 11, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 14))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_start == date(2026, 4, 20)
    assert state.extension_count == 1
    assert state.coke_day == 25
    assert state.coke_event_id == 20


def test_coke_extended_after_finished_coke() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-20"},
            datetime(2026, 4, 20, 9, tzinfo=UTC),
        ),
        _ev(
            15,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 10, 12, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.COKE_EXTENDED,
            {"previous_event_id": 15, "start_date": "2026-05-12"},
            datetime(2026, 5, 12, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 12))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_start == date(2026, 5, 12)
    assert state.coke_day == 1
    assert state.coke_event_id == 20
    assert state.extension_count == 0


# ===== Phase S20a: period_date preservation =====


def test_coke_active_carries_period_date() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-12"},
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 12, 9, tzinfo=UTC),
        ),
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-13"},
            datetime(2026, 4, 13, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 15))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.period_date == date(2026, 4, 12)


def test_closed_success_carries_period_date() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-12"},
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 12, 9, tzinfo=UTC),
        ),
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-13"},
            datetime(2026, 4, 13, 9, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 3, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 5))
    assert state.coke_kind == CokeKind.FINISHED
    assert state.period_date == date(2026, 4, 12)


def test_closed_negative_stopped_coke_carries_period_date() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-12"},
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 12, 9, tzinfo=UTC),
        ),
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-13"},
            datetime(2026, 4, 13, 9, tzinfo=UTC),
        ),
        _ev(
            14,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 9,
                "reason_code": "stopped_coke",
                "short_ru": "побочки",
                "short_uz": "yon",
            },
            datetime(2026, 4, 25, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 26))
    assert state.coke_kind == CokeKind.STOPPED
    assert state.period_date == date(2026, 4, 12)


def test_standalone_period_started_produces_started_empty() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {
                "previous_event_id": 7,
                "reason_code": "period_started",
                "period_date": "2026-04-25",
            },
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 1))
    assert state.period_kind == PeriodKind.STARTED
    assert state.coke_kind == CokeKind.EMPTY
    assert state.period_date == date(2026, 4, 25)


def test_period_started_followed_by_coke_still_produces_coke_active() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 1))
    assert state.period_kind == PeriodKind.STARTED
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.period_date == date(2026, 4, 25)
    assert state.coke_start == date(2026, 4, 25)


def test_period_started_reads_period_date_from_payload() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {
                "previous_event_id": 7,
                "reason_code": "period_started",
                "period_date": "2026-04-20",
            },
            datetime(2026, 4, 20, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 1))
    assert state.period_date == date(2026, 4, 20)


def test_period_date_reset_on_new_cycle() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-12"},
            datetime(2026, 4, 5, 10, tzinfo=UTC),
        ),
        _ev(
            8,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 12, 9, tzinfo=UTC),
        ),
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-13"},
            datetime(2026, 4, 13, 9, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 3, 11, tzinfo=UTC),
        ),
        _ev(
            55,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-15"},
            datetime(2026, 6, 1, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 5))
    assert state.period_kind == PeriodKind.WAITING
    assert state.period_date is None


# ===== Phase S28: Fold bug fixes =====


def test_closed_success_reads_end_date_from_payload() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-14"},
            datetime(2026, 5, 14, 9, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.ACTION_COMPLETED,
            {
                "previous_event_id": 9,
                "reason_code": "coke_course_finished",
                "end_date": "2026-06-02",
            },
            datetime(2026, 6, 5, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 6))
    assert state.coke_kind == CokeKind.FINISHED
    assert state.closed_at == date(2026, 6, 2)
    assert state.coke_total_days == 20


def test_waiting_period_reschedule_carries_full_text() -> None:
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-14"},
            datetime(2026, 5, 7, 10, tzinfo=UTC),
        ),
        _ev(
            10,
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 7,
                "new_expected_date": "2026-05-29",
                "short_ru": "врач сказал подождать",
                "short_uz": "shifokor kutish kerak dedi",
                "full_ru": "Врач сказал подождать две недели.",
                "full_uz": "Shifokor ikki hafta kutish kerak dedi.",
            },
            datetime(2026, 5, 14, 12, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 15))
    assert state.period_kind == PeriodKind.WAITING
    assert state.period_full_ru == "Врач сказал подождать две недели."
    assert state.period_full_uz == "Shifokor ikki hafta kutish kerak dedi."


def test_coke_extended_preserves_original_start_when_active() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-14"},
            datetime(2026, 5, 14, 9, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.COKE_EXTENDED,
            {"previous_event_id": 9, "start_date": "2026-05-24"},
            datetime(2026, 5, 24, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 24))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_start == date(2026, 5, 14)
    assert state.extension_count == 1
    assert state.coke_day == 11
    assert state.coke_event_id == 20


def test_coke_two_extensions_compound() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-14"},
            datetime(2026, 5, 14, 9, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.COKE_EXTENDED,
            {"previous_event_id": 9, "start_date": "2026-05-24"},
            datetime(2026, 5, 24, 10, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.COKE_EXTENDED,
            {"previous_event_id": 20, "start_date": "2026-06-14"},
            datetime(2026, 6, 14, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 14))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_start == date(2026, 5, 14)
    assert state.extension_count == 2


def test_coke_extended_carries_full_text() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-14"},
            datetime(2026, 5, 14, 9, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.COKE_EXTENDED,
            {
                "previous_event_id": 9,
                "start_date": "2026-05-24",
                "short_ru": "врач назначил ещё пачку",
                "short_uz": "shifokor yana tayinladi",
                "full_ru": "Врач назначил ещё одну пачку.",
                "full_uz": "Shifokor yana bir pachka tayinladi.",
            },
            datetime(2026, 5, 24, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 25))
    assert state.coke_full_ru == "Врач назначил ещё одну пачку."
    assert state.coke_full_uz == "Shifokor yana bir pachka tayinladi."


def test_closed_success_carries_extension_count() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-14"},
            datetime(2026, 5, 14, 9, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.COKE_EXTENDED,
            {"previous_event_id": 9, "start_date": "2026-05-24"},
            datetime(2026, 5, 24, 10, tzinfo=UTC),
        ),
        _ev(
            40,
            EventType.ACTION_COMPLETED,
            {
                "previous_event_id": 20,
                "reason_code": "coke_course_finished",
                "end_date": "2026-06-20",
            },
            datetime(2026, 6, 21, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 22))
    assert state.coke_kind == CokeKind.FINISHED
    assert state.extension_count == 1
    assert state.closed_at == date(2026, 6, 20)


def test_closed_negative_stopped_coke_carries_extension_count() -> None:
    events = [
        _ev(
            9,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-14"},
            datetime(2026, 5, 14, 9, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.COKE_EXTENDED,
            {"previous_event_id": 9, "start_date": "2026-05-24"},
            datetime(2026, 5, 24, 10, tzinfo=UTC),
        ),
        _ev(
            25,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 20,
                "reason_code": "stopped_coke",
                "stop_date": "2026-06-01",
                "short_ru": "побочки",
                "short_uz": "yon",
            },
            datetime(2026, 6, 2, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 3))
    assert state.coke_kind == CokeKind.STOPPED
    assert state.extension_count == 1


def test_period_full_carries_through_period_started() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-14"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_expected_date": "2026-05-20",
                "full_ru": "муж в командировке",
                "full_uz": "eri safarda",
                "short_ru": "командировка",
                "short_uz": "safar",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-16"},
            datetime(2026, 5, 16, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 17))
    assert state.period_kind == PeriodKind.STARTED
    assert state.coke_kind == CokeKind.EMPTY
    assert state.period_full_ru == "муж в командировке"
    assert state.period_full_uz == "eri safarda"


def test_coke_full_carries_through_coke_finished() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-01"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-05"},
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-06"},
            datetime(2026, 5, 6, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.COKE_EXTENDED,
            {
                "start_date": "2026-05-06",
                "full_ru": "врач назначил ещё месяц",
                "full_uz": "shifokor yana bir oy tayinladi",
                "short_ru": "ещё месяц",
                "short_uz": "yana bir oy",
            },
            datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
        _ev(
            5,
            EventType.ACTION_COMPLETED,
            {"reason_code": "coke_course_finished", "end_date": "2026-06-16"},
            datetime(2026, 6, 16, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 17))
    assert state.coke_kind == CokeKind.FINISHED
    assert state.coke_full_ru == "врач назначил ещё месяц"
    assert state.coke_full_uz == "shifokor yana bir oy tayinladi"


def test_period_cancelled_reads_cancel_date_from_payload() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-14"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 1,
                "reason_code": "period_cancelled",
                "short_ru": "муж против",
                "short_uz": "eri qarshi",
                "cancel_date": "2026-05-12",
                "full_ru": "муж запретил",
                "full_uz": "eri taqiqladi",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 5, 13, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 14))
    assert state.period_kind == PeriodKind.CANCELLED
    assert state.closed_at == date(2026, 5, 12)


def test_period_cancelled_fallback_to_created_at_when_no_cancel_date() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-14"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 1,
                "reason_code": "period_cancelled",
                "short_ru": "муж против",
                "short_uz": "eri qarshi",
                "full_ru": "муж запретил",
                "full_uz": "eri taqiqladi",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 5, 13, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 14))
    assert state.closed_at == date(2026, 5, 13)


# ===== Phase S31: accordion isolation =====


def test_coke_extended_writes_coke_full_not_period_full() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-10"},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-11"},
            datetime(2026, 5, 11, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.COKE_EXTENDED,
            {
                "start_date": "2026-05-11",
                "full_ru": "Врач назначил ещё месяц.",
                "full_uz": "Shifokor yana bir oy tayinladi.",
            },
            datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 25))
    assert state.coke_kind == CokeKind.ACTIVE
    assert state.coke_full_ru == "Врач назначил ещё месяц."
    assert state.period_full_ru == ""


def test_action_extended_period_writes_period_full_not_coke_full() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_expected_date": "2026-05-15",
                "full_ru": "Муж в командировке.",
                "full_uz": "Eri safarda.",
            },
            datetime(2026, 5, 8, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 12))
    assert state.period_kind == PeriodKind.WAITING
    assert state.period_full_ru == "Муж в командировке."
    assert state.coke_full_ru == ""


def test_stopped_coke_preserves_period_full() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_expected_date": "2026-05-15",
                "full_ru": "Перенос из-за работы.",
                "full_uz": "Ish tufayli.",
            },
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-15"},
            datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-16"},
            datetime(2026, 5, 16, 10, tzinfo=UTC),
        ),
        _ev(
            5,
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "stopped_coke",
                "stop_date": "2026-05-20",
                "short_ru": "бросила",
                "short_uz": "tashladi",
                "full_ru": "Побочные эффекты.",
                "full_uz": "Yon ta'sirlar.",
            },
            datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 25))
    assert state.period_full_ru == "Перенос из-за работы."
    assert state.coke_full_ru == "Побочные эффекты."


def test_period_cancelled_writes_period_full() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "period_cancelled",
                "cancel_date": "2026-05-08",
                "short_ru": "муж против",
                "short_uz": "eri qarshi",
                "full_ru": "Муж против программы.",
                "full_uz": "Eri dasturga qarshi.",
            },
            datetime(2026, 5, 8, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 10))
    assert state.period_full_ru == "Муж против программы."
    assert state.coke_full_ru == ""


# ===== S31: dual kinds =====


def test_period_waiting_sets_period_kind() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 5))
    assert state.period_kind == PeriodKind.WAITING
    assert state.coke_kind == CokeKind.EMPTY


def test_coke_active_sets_both_kinds() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-10"},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-11"},
            datetime(2026, 5, 11, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 15))
    assert state.period_kind == PeriodKind.STARTED
    assert state.coke_kind == CokeKind.ACTIVE


def test_period_started_without_coke_yet() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-10"},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 12))
    assert state.period_kind == PeriodKind.STARTED
    assert state.coke_kind == CokeKind.EMPTY


def test_coke_finished_sets_coke_kind_finished() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-10"},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-11"},
            datetime(2026, 5, 11, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_COMPLETED,
            {"reason_code": "coke_course_finished", "end_date": "2026-05-31"},
            datetime(2026, 5, 31, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 1))
    assert state.period_kind == PeriodKind.STARTED
    assert state.coke_kind == CokeKind.FINISHED


def test_carry_forward_period_full_through_coke_course() -> None:
    events = [
        _ev(
            1,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            2,
            EventType.ACTION_EXTENDED,
            {
                "previous_event_id": 1,
                "new_expected_date": "2026-05-15",
                "full_ru": "Перенос.",
                "full_uz": "Ko'chirish.",
            },
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        ),
        _ev(
            3,
            EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-05-15"},
            datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
        _ev(
            4,
            EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-05-16"},
            datetime(2026, 5, 16, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 20))
    assert state.period_full_ru == "Перенос."
    assert state.coke_full_ru == ""
