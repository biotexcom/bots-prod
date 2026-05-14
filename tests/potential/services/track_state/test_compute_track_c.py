"""Full coverage for compute_track_c (S6)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackStateKind
from potential.services.track_state.other import (
    _CLOSED_KINDS,
    compute_track_c,
)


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


# ===== Scenario tests =====


def test_empty_events_returns_empty_state() -> None:
    state = compute_track_c([], now=date(2026, 4, 25))
    assert state.kind == TrackStateKind.EMPTY
    assert state.description_ru == ""
    assert state.description_uz == ""
    assert state.end_date is None
    assert state.overdue_days == 0
    assert state.extension_count == 0
    assert state.other_event_id is None


def test_scheduled_other_opens_active() -> None:
    e = _ev(
        15,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "кредит закрыть до конца месяца",
            "short_uz": "oy oxirigacha kreditni yopish",
            "end_date": "2026-04-30",
            "lang": "ru",
            "normalized_by_llm": True,
        },
        datetime(2026, 4, 20, 11, 30, tzinfo=UTC),
    )
    state = compute_track_c([e], now=date(2026, 4, 20))
    assert state.kind == TrackStateKind.OTHER_ACTIVE
    assert state.description_ru == "кредит закрыть до конца месяца"
    assert state.description_uz == "oy oxirigacha kreditni yopish"
    assert state.end_date == date(2026, 4, 30)
    assert state.overdue_days == 0
    assert state.extension_count == 0
    assert state.other_event_id == 15


def test_scheduled_other_overdue_today_zero() -> None:
    """now == end_date -> overdue_days == 0 (boundary inclusive)."""
    e = _ev(
        15,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "x",
            "short_uz": "x",
            "end_date": "2026-04-30",
        },
        datetime(2026, 4, 20, 11, tzinfo=UTC),
    )
    state = compute_track_c([e], now=date(2026, 4, 30))
    assert state.kind == TrackStateKind.OTHER_ACTIVE
    assert state.overdue_days == 0


def test_scheduled_other_overdue_one_day_late() -> None:
    e = _ev(
        15,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "x",
            "short_uz": "x",
            "end_date": "2026-04-30",
        },
        datetime(2026, 4, 20, 11, tzinfo=UTC),
    )
    state = compute_track_c([e], now=date(2026, 5, 1))
    assert state.kind == TrackStateKind.OTHER_ACTIVE
    assert state.overdue_days == 1


def test_extended_bumps_count_and_end_date() -> None:
    events = [
        _ev(
            15,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "other",
                "short_ru": "x",
                "short_uz": "x",
                "end_date": "2026-04-30",
            },
            datetime(2026, 4, 20, 11, tzinfo=UTC),
        ),
        _ev(
            18,
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 15, "new_end_date": "2026-05-15"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            22,
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 18, "new_end_date": "2026-05-30"},
            datetime(2026, 5, 14, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 5, 14))
    assert state.kind == TrackStateKind.OTHER_ACTIVE
    assert state.end_date == date(2026, 5, 30)
    assert state.extension_count == 2
    assert state.other_event_id == 15
    assert state.overdue_days == 0


def test_extended_unrelated_chain_ignored() -> None:
    """ACTION_EXTENDED with previous_event_id pointing outside Track C is ignored."""
    events = [
        _ev(
            15,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "other",
                "short_ru": "x",
                "short_uz": "x",
                "end_date": "2026-04-30",
            },
            datetime(2026, 4, 20, 11, tzinfo=UTC),
        ),
        _ev(
            99,
            EventType.ACTION_EXTENDED,
            # previous_event_id = 7 -> Track A's waiting_event_id, not in chain.
            {"previous_event_id": 7, "new_end_date": "2026-12-31"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 4, 25))
    assert state.kind == TrackStateKind.OTHER_ACTIVE
    assert state.end_date == date(2026, 4, 30)
    assert state.extension_count == 0


def test_completed_done_closes_success() -> None:
    events = [
        _ev(
            15,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "other",
                "short_ru": "x",
                "short_uz": "x",
                "end_date": "2026-04-30",
            },
            datetime(2026, 4, 20, 11, tzinfo=UTC),
        ),
        _ev(
            21,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 15, "reason_code": "done"},
            datetime(2026, 4, 28, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 4, 29))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.closed_at == date(2026, 4, 28)
    assert state.closed_reason_code == "done"
    assert state.other_event_id == 15
    assert state.end_date == date(2026, 4, 30)


def test_cancelled_other_cancelled_closes_negative() -> None:
    events = [
        _ev(
            15,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "other",
                "short_ru": "кредит",
                "short_uz": "kredit",
                "end_date": "2026-04-30",
            },
            datetime(2026, 4, 20, 11, tzinfo=UTC),
        ),
        _ev(
            17,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 15,
                "reason_code": "other_cancelled",
                "short_ru": "передумала",
                "short_uz": "fikrini o'zgartirdi",
                "lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 4, 22, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 4, 23))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "other_cancelled"
    assert state.closed_reason_ru == "передумала"
    assert state.closed_reason_uz == "fikrini o'zgartirdi"
    assert state.closed_at == date(2026, 4, 22)
    assert state.description_ru == "кредит"
    assert state.description_uz == "kredit"


def test_compute_track_c_carries_full_text_from_other_active() -> None:
    """S13 sub-scope A — OTHER_ACTIVE state carries full_ru/full_uz from payload."""
    e = _ev(
        80,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "Кредит закрыть",
            "short_uz": "Kreditni yopish",
            "full_ru": "Закрыть автокредит до 30 апреля.",
            "full_uz": "30-aprelgacha avtokreditni yopish.",
            "end_date": "2026-04-30",
        },
        datetime(2026, 4, 20, 11, tzinfo=UTC),
    )
    state = compute_track_c([e], now=date(2026, 4, 22))
    assert state.kind == TrackStateKind.OTHER_ACTIVE
    assert state.full_ru == "Закрыть автокредит до 30 апреля."
    assert state.full_uz == "30-aprelgacha avtokreditni yopish."


def test_compute_track_c_carries_full_text_from_other_cancelled() -> None:
    """S13 sub-scope A: CLOSED_NEGATIVE Track C carries full_*/uz from cancel."""
    events = [
        _ev(
            85,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "other",
                "short_ru": "Кредит",
                "short_uz": "Kredit",
                "end_date": "2026-04-30",
            },
            datetime(2026, 4, 20, 11, tzinfo=UTC),
        ),
        _ev(
            86,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 85,
                "reason_code": "other_cancelled",
                "short_ru": "не нужно",
                "short_uz": "kerak emas",
                "full_ru": "Решила пока не закрывать кредит.",
                "full_uz": "Hozircha kreditni yopmaslikni qaror qildi.",
            },
            datetime(2026, 4, 22, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 4, 23))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.full_ru == "Решила пока не закрывать кредит."
    assert state.full_uz == "Hozircha kreditni yopmaslikni qaror qildi."


def test_action_extended_preserves_original_when_no_full_text() -> None:
    """Mutation killer: empty full_ru in EXTENDED must keep original full_ru."""
    scheduled = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "пьёт витамины",
            "short_uz": "vitamin ichmoqda",
            "full_ru": "оригинальный полный текст",
            "full_uz": "asl to'liq matn",
            "end_date": "2026-05-18",
        },
        datetime(2026, 5, 10, tzinfo=UTC),
    )
    extended = _ev(
        11,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 10,
            "new_end_date": "2026-05-25",
        },
        datetime(2026, 5, 17, tzinfo=UTC),
    )
    state = compute_track_c([scheduled, extended], now=date(2026, 5, 17))
    assert state.full_ru == "оригинальный полный текст"
    assert state.full_uz == "asl to'liq matn"


def test_action_extended_carries_full_text() -> None:
    """S29 Bug #5: reschedule must update full_ru/full_uz from event payload."""
    scheduled = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "пьёт витамины",
            "short_uz": "vitamin ichmoqda",
            "full_ru": "пьёт витамины",
            "full_uz": "vitamin ichmoqda",
            "end_date": "2026-05-18",
        },
        datetime(2026, 5, 10, tzinfo=UTC),
    )
    extended = _ev(
        11,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 10,
            "new_end_date": "2026-05-25",
            "short_ru": "ещё не закончила курс",
            "short_uz": "hali kursni tugatmadi",
            "full_ru": "ещё не закончила курс",
            "full_uz": "hali kursni tugatmadi",
        },
        datetime(2026, 5, 17, tzinfo=UTC),
    )
    state = compute_track_c([scheduled, extended], now=date(2026, 5, 17))
    assert state.full_ru == "ещё не закончила курс"
    assert state.full_uz == "hali kursni tugatmadi"


def test_action_completed_uses_completion_date_from_payload() -> None:
    """S29 Bug #7: fold must read completion_date from payload, not ev.created_at."""
    scheduled = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "пьёт витамины",
            "short_uz": "vitamin ichmoqda",
            "end_date": "2026-05-18",
        },
        datetime(2026, 5, 10, tzinfo=UTC),
    )
    completed = _ev(
        11,
        EventType.ACTION_COMPLETED,
        {
            "previous_event_id": 10,
            "reason_code": "done",
            "completion_date": "2026-05-16",
        },
        datetime(2026, 5, 18, tzinfo=UTC),
    )
    state = compute_track_c([scheduled, completed], now=date(2026, 5, 18))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.closed_at == date(2026, 5, 16)


def test_action_completed_carries_full_text() -> None:
    """S29 Bug #8: CLOSED_SUCCESS must preserve full_ru/full_uz."""
    scheduled = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "пьёт витамины",
            "short_uz": "vitamin ichmoqda",
            "full_ru": "пьёт витамины полный текст",
            "full_uz": "vitamin ichmoqda to'liq matn",
            "end_date": "2026-05-18",
        },
        datetime(2026, 5, 10, tzinfo=UTC),
    )
    completed = _ev(
        11,
        EventType.ACTION_COMPLETED,
        {
            "previous_event_id": 10,
            "reason_code": "done",
            "completion_date": "2026-05-16",
        },
        datetime(2026, 5, 18, tzinfo=UTC),
    )
    state = compute_track_c([scheduled, completed], now=date(2026, 5, 18))
    assert state.full_ru == "пьёт витамины полный текст"
    assert state.full_uz == "vitamin ichmoqda to'liq matn"


def test_completed_after_extension_preserves_extended_full_text() -> None:
    """Mutation killer: COMPLETED after EXTENDED carries the extended full text."""
    scheduled = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "original",
            "short_uz": "original_uz",
            "full_ru": "original full",
            "full_uz": "original full uz",
            "end_date": "2026-05-18",
        },
        datetime(2026, 5, 10, tzinfo=UTC),
    )
    extended = _ev(
        11,
        EventType.ACTION_EXTENDED,
        {
            "previous_event_id": 10,
            "new_end_date": "2026-05-25",
            "full_ru": "extended full",
            "full_uz": "extended full uz",
        },
        datetime(2026, 5, 17, tzinfo=UTC),
    )
    completed = _ev(
        12,
        EventType.ACTION_COMPLETED,
        {
            "previous_event_id": 10,
            "reason_code": "done",
            "completion_date": "2026-05-20",
        },
        datetime(2026, 5, 20, tzinfo=UTC),
    )
    state = compute_track_c([scheduled, extended, completed], now=date(2026, 5, 20))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.full_ru == "extended full"
    assert state.full_uz == "extended full uz"
    assert state.closed_at == date(2026, 5, 20)


def test_action_cancelled_reads_cancel_date_from_payload() -> None:
    """S29 Bug #6 fold: cancel_date from payload, fallback to ev.created_at."""
    scheduled = _ev(
        10,
        EventType.ACTION_SCHEDULED,
        {
            "kind": "other",
            "short_ru": "пьёт витамины",
            "short_uz": "vitamin ichmoqda",
            "end_date": "2026-05-18",
        },
        datetime(2026, 5, 10, tzinfo=UTC),
    )
    cancelled = _ev(
        11,
        EventType.ACTION_CANCELLED,
        {
            "previous_event_id": 10,
            "reason_code": "other_cancelled",
            "short_ru": "передумала",
            "short_uz": "fikrdan qaytdi",
            "full_ru": "передумала",
            "full_uz": "fikrdan qaytdi",
            "cancel_date": "2026-05-12",
        },
        datetime(2026, 5, 18, tzinfo=UTC),
    )
    state = compute_track_c([scheduled, cancelled], now=date(2026, 5, 18))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_at == date(2026, 5, 12)


def test_reopen_after_close() -> None:
    """A new ACTION_SCHEDULED(other) after CLOSED_NEGATIVE opens fresh OTHER_ACTIVE."""
    events = [
        _ev(
            15,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "other",
                "short_ru": "первое",
                "short_uz": "birinchi",
                "end_date": "2026-04-30",
            },
            datetime(2026, 4, 20, 11, tzinfo=UTC),
        ),
        _ev(
            17,
            EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 15,
                "reason_code": "other_cancelled",
                "short_ru": "передумала",
                "short_uz": "fikrini o'zgartirdi",
            },
            datetime(2026, 4, 22, 10, tzinfo=UTC),
        ),
        _ev(
            33,
            EventType.ACTION_SCHEDULED,
            {
                "kind": "other",
                "short_ru": "второе действие",
                "short_uz": "ikkinchi harakat",
                "end_date": "2026-05-30",
            },
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 5, 1))
    assert state.kind == TrackStateKind.OTHER_ACTIVE
    assert state.description_ru == "второе действие"
    assert state.description_uz == "ikkinchi harakat"
    assert state.end_date == date(2026, 5, 30)
    assert state.other_event_id == 33
    assert state.extension_count == 0
    assert state.closed_at is None
    assert state.closed_reason_code is None


def test_orphan_action_extended() -> None:
    """ACTION_EXTENDED with no prior ACTION_SCHEDULED -> ignored, state EMPTY."""
    events = [
        _ev(
            99,
            EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_end_date": "2026-12-31"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 4, 25))
    assert state.kind == TrackStateKind.EMPTY
    assert state.end_date is None
    assert state.extension_count == 0


def test_orphan_completed_done_ignored() -> None:
    """ACTION_COMPLETED(done) without prior schedule stays EMPTY."""
    events = [
        _ev(
            21,
            EventType.ACTION_COMPLETED,
            {"previous_event_id": 1, "reason_code": "done"},
            datetime(2026, 4, 28, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 4, 29))
    assert state.kind == TrackStateKind.EMPTY


def test_ignores_events_from_other_tracks() -> None:
    """Track A/B events MUST NOT influence Track C state."""
    events = [
        _ev(
            7,
            EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            5,
            EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-04-22"},
            datetime(2026, 4, 18, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_c(events, now=date(2026, 4, 22))
    assert state.kind == TrackStateKind.EMPTY


# ===== Hypothesis property tests =====


@st.composite
def _scheduled_other_event(draw: st.DrawFn) -> CandidateEvent:
    eid = draw(st.integers(min_value=1, max_value=1_000_000))
    payload_date = draw(
        st.dates(min_value=date(2025, 1, 1), max_value=date(2027, 12, 31)),
    )
    payload: dict[str, Any] = {
        "kind": "other",
        "short_ru": "x",
        "short_uz": "x",
        "end_date": payload_date.isoformat(),
    }
    when = draw(
        st.datetimes(
            min_value=datetime(2025, 1, 1),
            max_value=datetime(2028, 1, 1),
            timezones=st.just(UTC),
        ),
    )
    return _ev(eid, EventType.ACTION_SCHEDULED, payload, when)


@settings(max_examples=100)
@given(events=st.lists(_scheduled_other_event(), max_size=10))
def test_compute_track_c_kind_in_valid_subset(
    events: list[CandidateEvent],
) -> None:
    """Track C only ever returns one of the kinds it cares about."""
    now = date(2026, 4, 25)
    state = compute_track_c(events, now=now)
    assert state.kind in {
        TrackStateKind.EMPTY,
        TrackStateKind.OTHER_ACTIVE,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    }


@settings(max_examples=100)
@given(events=st.lists(_scheduled_other_event(), max_size=10))
def test_compute_track_c_non_negative_counters(
    events: list[CandidateEvent],
) -> None:
    """All integer counters in the returned state are non-negative."""
    now = date(2026, 4, 25)
    state = compute_track_c(events, now=now)
    assert state.overdue_days >= 0
    assert state.extension_count >= 0


@settings(max_examples=100)
@given(events=st.lists(_scheduled_other_event(), max_size=10))
def test_compute_track_c_closed_at_iff_closed(
    events: list[CandidateEvent],
) -> None:
    """closed_at is None iff kind is not in _CLOSED_KINDS."""
    state = compute_track_c(events, now=date(2026, 4, 25))
    if state.kind in _CLOSED_KINDS:
        assert state.closed_at is not None
    else:
        assert state.closed_at is None


@settings(max_examples=100)
@given(events=st.lists(_scheduled_other_event(), max_size=10))
def test_compute_track_c_is_deterministic(
    events: list[CandidateEvent],
) -> None:
    """Same inputs -> same state, regardless of how many times we call it."""
    now = date(2026, 4, 25)
    s1 = compute_track_c(events, now=now)
    s2 = compute_track_c(events, now=now)
    assert s1 == s2
