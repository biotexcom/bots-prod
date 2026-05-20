"""compute_track_d — pure fold tests for Track D (DIF + Flight) events."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.track_state.dif import compute_track_d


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


def test_empty_when_no_events() -> None:
    state = compute_track_d([])
    assert state.dif_phase is None
    assert state.flight_phase is None


def test_empty_when_only_non_track_d_events() -> None:
    e = _ev(
        1,
        EventType.ADDED_TO_PIPELINE,
        {"disposition": "wants_program"},
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.dif_phase is None
    assert state.flight_phase is None


def test_dif_rescheduled() -> None:
    e = _ev(
        10,
        EventType.DIF_RESCHEDULED,
        {"new_date": "2026-05-15"},
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.dif_phase == "rescheduled"
    assert state.dif_date == date(2026, 5, 15)
    assert state.flight_phase is None


def test_dif_rescheduled_with_llm() -> None:
    e = _ev(
        10,
        EventType.DIF_RESCHEDULED,
        {
            "new_date": "2026-05-15",
            "short_ru": "ждём анализы",
            "short_uz": "tahlillar kutamiz",
            "full_ru": "врач попросил пересдать",
            "full_uz": "shifokor qayta topshirishni so'radi",
        },
        datetime(2026, 5, 1, 10, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.dif_phase == "rescheduled"
    assert state.dif_date == date(2026, 5, 15)
    assert state.dif_short_ru == "ждём анализы"
    assert state.dif_short_uz == "tahlillar kutamiz"
    assert state.dif_full_ru == "врач попросил пересдать"
    assert state.dif_full_uz == "shifokor qayta topshirishni so'radi"


def test_dif_injected() -> None:
    e = _ev(
        20,
        EventType.DIF_INJECTED,
        {"date": "2026-05-06"},
        datetime(2026, 5, 6, 12, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.dif_phase == "injected"
    assert state.dif_date == date(2026, 5, 6)
    assert state.dif_short_ru == ""
    assert state.dif_short_uz == ""
    assert state.dif_full_ru == ""
    assert state.dif_full_uz == ""


def test_dif_skipped() -> None:
    e = _ev(
        30,
        EventType.DIF_SKIPPED,
        {
            "short_ru": "передумала",
            "short_uz": "fikrdan qaytdi",
            "full_ru": "боится побочных эффектов",
            "full_uz": "yon ta'sirlardan qo'rqadi",
            "original_lang": "ru",
            "normalized_by_llm": True,
        },
        datetime(2026, 5, 6, 12, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.dif_phase == "skipped"
    assert state.dif_date == date(2026, 5, 6)
    assert state.dif_short_ru == "передумала"
    assert state.dif_full_ru == "боится побочных эффектов"


def test_flight_rescheduled() -> None:
    e = _ev(
        40,
        EventType.FLIGHT_RESCHEDULED,
        {"new_date": "2026-05-20"},
        datetime(2026, 5, 10, 10, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.flight_phase == "rescheduled"
    assert state.flight_date == date(2026, 5, 20)
    assert state.dif_phase is None


def test_flight_rescheduled_with_llm() -> None:
    e = _ev(
        40,
        EventType.FLIGHT_RESCHEDULED,
        {
            "new_date": "2026-05-20",
            "short_ru": "перенос рейса",
            "short_uz": "reys ko'chirildi",
            "full_ru": "билеты дорогие",
            "full_uz": "chiptalar qimmat",
        },
        datetime(2026, 5, 10, 10, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.flight_phase == "rescheduled"
    assert state.flight_short_ru == "перенос рейса"
    assert state.flight_full_ru == "билеты дорогие"


def test_not_flown() -> None:
    e = _ev(
        50,
        EventType.NOT_FLOWN,
        {
            "short_ru": "отменили",
            "short_uz": "bekor qilindi",
            "full_ru": "проблемы с документами",
            "full_uz": "hujjatlar bilan muammo",
            "original_lang": "ru",
            "normalized_by_llm": True,
        },
        datetime(2026, 5, 15, 12, tzinfo=UTC),
    )
    state = compute_track_d([e])
    assert state.flight_phase == "not_flown"
    assert state.flight_date == date(2026, 5, 15)
    assert state.flight_short_ru == "отменили"
    assert state.flight_full_ru == "проблемы с документами"


# === Multi-event sequences ===


def test_sur_only_full_path_dif_then_flight() -> None:
    events = [
        _ev(
            10,
            EventType.DIF_RESCHEDULED,
            {"new_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.DIF_INJECTED,
            {"date": "2026-05-10"},
            datetime(2026, 5, 10, 12, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.FLIGHT_RESCHEDULED,
            {"new_date": "2026-05-25"},
            datetime(2026, 5, 11, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.dif_phase == "injected"
    assert state.dif_date == date(2026, 5, 10)
    assert state.flight_phase == "rescheduled"
    assert state.flight_date == date(2026, 5, 25)


def test_sur_donor_path_flight_only() -> None:
    events = [
        _ev(
            40,
            EventType.FLIGHT_RESCHEDULED,
            {"new_date": "2026-05-20"},
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.dif_phase is None
    assert state.flight_phase == "rescheduled"
    assert state.flight_date == date(2026, 5, 20)


def test_dif_injected_carries_forward_full_text() -> None:
    """S29: DIF_INJECTED must preserve full_ru/full_uz from prior rescheduled state."""
    rescheduled = _ev(
        10,
        EventType.DIF_RESCHEDULED,
        {
            "new_date": "2026-05-20",
            "short_ru": "перенесли",
            "short_uz": "ko'chirildi",
            "full_ru": "перенесли на следующую неделю",
            "full_uz": "keyingi haftaga ko'chirildi",
        },
        datetime(2026, 5, 10, tzinfo=UTC),
    )
    injected = _ev(
        11,
        EventType.DIF_INJECTED,
        {"date": "2026-05-18"},
        datetime(2026, 5, 18, tzinfo=UTC),
    )
    state = compute_track_d([rescheduled, injected])
    assert state.dif_phase == "injected"
    assert state.dif_date == date(2026, 5, 18)
    assert state.dif_full_ru == "перенесли на следующую неделю"
    assert state.dif_full_uz == "keyingi haftaga ko'chirildi"


def test_dif_skipped_reads_skip_date_from_payload() -> None:
    """S29: DIF_SKIPPED must read skip_date from payload, not ev.created_at."""
    skipped = _ev(
        10,
        EventType.DIF_SKIPPED,
        {
            "short_ru": "отказалась",
            "short_uz": "rad etdi",
            "full_ru": "отказалась от укола",
            "full_uz": "ukoldan rad etdi",
            "skip_date": "2026-05-12",
        },
        datetime(2026, 5, 18, tzinfo=UTC),
    )
    state = compute_track_d([skipped])
    assert state.dif_phase == "skipped"
    assert state.dif_date == date(2026, 5, 12)


def test_dif_skipped_fallback_to_created_at_when_no_skip_date() -> None:
    """S29: Old events without skip_date fall back to ev.created_at.date()."""
    skipped = _ev(
        10,
        EventType.DIF_SKIPPED,
        {
            "short_ru": "отказалась",
            "short_uz": "rad etdi",
            "full_ru": "отказалась от укола",
            "full_uz": "ukoldan rad etdi",
        },
        datetime(2026, 5, 18, tzinfo=UTC),
    )
    state = compute_track_d([skipped])
    assert state.dif_date == date(2026, 5, 18)


def test_dif_skipped_then_retry_then_injected() -> None:
    events = [
        _ev(
            10,
            EventType.DIF_SKIPPED,
            {
                "short_ru": "x",
                "short_uz": "x",
                "full_ru": "x",
                "full_uz": "x",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.DIF_RESCHEDULED,
            {"new_date": "2026-05-15"},
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        ),
        _ev(
            30,
            EventType.DIF_INJECTED,
            {"date": "2026-05-15"},
            datetime(2026, 5, 15, 12, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.dif_phase == "injected"
    assert state.dif_date == date(2026, 5, 15)
    assert state.dif_short_ru == ""
    assert state.dif_full_ru == ""
    assert state.dif_full_uz == ""


def test_not_flown_then_retry() -> None:
    events = [
        _ev(
            10,
            EventType.NOT_FLOWN,
            {
                "short_ru": "x",
                "short_uz": "x",
                "full_ru": "x",
                "full_uz": "x",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.FLIGHT_RESCHEDULED,
            {"new_date": "2026-06-01"},
            datetime(2026, 5, 15, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.flight_phase == "rescheduled"
    assert state.flight_date == date(2026, 6, 1)
    assert state.flight_short_ru == ""


def test_multiple_reschedules_last_wins() -> None:
    events = [
        _ev(
            10,
            EventType.DIF_RESCHEDULED,
            {"new_date": "2026-05-10"},
            datetime(2026, 5, 1, 10, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.DIF_RESCHEDULED,
            {"new_date": "2026-05-20", "short_ru": "final", "short_uz": "oxirgi"},
            datetime(2026, 5, 8, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.dif_phase == "rescheduled"
    assert state.dif_date == date(2026, 5, 20)
    assert state.dif_short_ru == "final"


def test_flown_sets_flight_phase() -> None:
    """S36: FLOWN is folded by compute_track_d for card rendering."""
    events = [
        _ev(
            10,
            EventType.DIF_INJECTED,
            {"date": "2026-05-05"},
            datetime(2026, 5, 5, 10, tzinfo=UTC),
        ),
        _ev(
            20,
            EventType.FLOWN,
            {"date": "2026-05-20"},
            datetime(2026, 5, 20, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.dif_phase == "injected"
    assert state.flight_phase == "flown"
    assert state.flight_date == date(2026, 5, 20)


def test_not_joined_folds_as_flight_not_flown() -> None:
    events = [
        _ev(
            1,
            EventType.CONTACT_NOT_JOINED_PROGRAM,
            {
                "short_ru": "муж запретил",
                "short_uz": "eri taqiqladi",
                "full_ru": "муж запретил в последний момент",
                "full_uz": "eri oxirgi daqiqada taqiqladi",
            },
            datetime(2026, 5, 10, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.flight_phase == "not_flown"
    assert state.flight_date == date(2026, 5, 10)
    assert state.flight_full_ru == "муж запретил в последний момент"


def test_not_flown_reads_date_from_payload() -> None:
    events = [
        _ev(
            1,
            EventType.NOT_FLOWN,
            {
                "short_ru": "муж запретил",
                "short_uz": "eri taqiqladi",
                "not_flown_date": "2026-06-08",
                "full_ru": "муж запретил",
                "full_uz": "eri taqiqladi",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 6, 10, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.flight_phase == "not_flown"
    assert state.flight_date == date(2026, 6, 8)


def test_not_flown_fallback_to_created_at() -> None:
    events = [
        _ev(
            1,
            EventType.NOT_FLOWN,
            {
                "short_ru": "отказ",
                "short_uz": "rad",
                "full_ru": "отказ",
                "full_uz": "rad",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 6, 10, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_d(events)
    assert state.flight_date == date(2026, 6, 10)
