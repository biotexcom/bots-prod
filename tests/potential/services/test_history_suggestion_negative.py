"""Tests for build_negative_event_suggestion — finds LATEST negative event."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime

import pytest

from libs.i18n import _lang_var
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.history_suggestion import build_negative_event_suggestion


def _ev(
    *,
    event_type: EventType,
    payload: dict[str, object] | None = None,
    created_at: datetime | None = None,
    id_: int = 1,
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=100,
        event_type=event_type,
        payload=payload or {},
        created_at=created_at or datetime(2026, 5, 1, tzinfo=UTC),
        created_by=1,
    )


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


class TestBuildNegativeEventSuggestion:
    def test_returns_none_when_no_events(self) -> None:
        assert build_negative_event_suggestion([]) is None

    def test_returns_none_when_no_negative_events(self) -> None:
        ev = _ev(event_type=EventType.ADDED_TO_PIPELINE)
        assert build_negative_event_suggestion([ev]) is None

    def test_finds_analysis_result_rejected(self) -> None:
        ev = _ev(
            event_type=EventType.ANALYSIS_RESULT,
            payload={
                "verdict": "rejected",
                "short_ru": "Низкий АМГ",
                "short_uz": "Past AMG",
                "full_ru": "АМГ ниже нормы",
                "full_uz": "AMG normadan past",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "Низкий АМГ"
        assert result.reason_uz == "Past AMG"

    def test_finds_analysis_donor_result_rejected(self) -> None:
        ev = _ev(
            event_type=EventType.ANALYSIS_DONOR_RESULT,
            payload={
                "verdict": "rejected",
                "short_ru": "Донор не подошёл",
                "short_uz": "Donor mos kelmadi",
                "full_ru": "Донор не подошёл по показателям",
                "full_uz": "Donor ko'rsatkichlar bo'yicha mos kelmadi",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "Донор не подошёл"

    def test_finds_dif_skipped(self) -> None:
        ev = _ev(
            event_type=EventType.DIF_SKIPPED,
            payload={
                "short_ru": "Передумала",
                "short_uz": "Boshqa fikrga keldi",
                "full_ru": "Передумала колоть",
                "full_uz": "Boshqa fikrga keldi",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.code == "negative_event"

    def test_finds_not_flown(self) -> None:
        ev = _ev(
            event_type=EventType.NOT_FLOWN,
            payload={
                "short_ru": "Нет визы",
                "short_uz": "Viza yo'q",
                "full_ru": "Виза не получена",
                "full_uz": "Viza olinmadi",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "Нет визы"

    def test_finds_treatment_not_treated(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "not_treated",
                "short_ru": "Не лечилась",
                "short_uz": "Davolanmadi",
                "full_ru": "Не пошла на лечение",
                "full_uz": "Davolanishga bormadi",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "Не лечилась"

    def test_ignores_analysis_result_ok(self) -> None:
        ev = _ev(
            event_type=EventType.ANALYSIS_RESULT,
            payload={
                "verdict": "ok",
                "short_ru": "Всё ок",
                "short_uz": "Hammasi yaxshi",
            },
        )
        assert build_negative_event_suggestion([ev]) is None

    def test_action_cancelled_unknown_reason_code_not_negative(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "some_unknown_code",
                "short_ru": "Отменила",
                "short_uz": "Bekor qildi",
            },
        )
        assert build_negative_event_suggestion([ev]) is None

    def test_returns_latest_by_position(self) -> None:
        old = _ev(
            id_=1,
            event_type=EventType.DIF_SKIPPED,
            payload={"short_ru": "Старая", "short_uz": "Eski"},
            created_at=datetime(2026, 4, 1, tzinfo=UTC),
        )
        new = _ev(
            id_=2,
            event_type=EventType.NOT_FLOWN,
            payload={"short_ru": "Новая", "short_uz": "Yangi"},
            created_at=datetime(2026, 5, 1, tzinfo=UTC),
        )
        result = build_negative_event_suggestion([old, new])
        assert result is not None
        assert result.reason_ru == "Новая"

    def test_empty_short_fields_still_returns_suggestion(self) -> None:
        ev = _ev(
            event_type=EventType.DIF_SKIPPED,
            payload={"short_ru": "", "short_uz": ""},
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == ""

    def test_contact_rejected_suggestion_wins_over_later_cancelled(self) -> None:
        rejected = _ev(
            id_=1,
            event_type=EventType.CONTACT_REJECTED,
            payload={"short_ru": "Камни в почках", "short_uz": "Buyrakda tosh"},
        )
        cancelled = _ev(
            id_=2,
            event_type=EventType.ACTION_CANCELLED,
            payload={"reason_code": "period_cancelled", "short_ru": "Месячные"},
        )
        result = build_negative_event_suggestion([rejected, cancelled])
        assert result is not None
        assert result.reason_ru == "Камни в почках"

    def test_suggestion_falls_back_to_full_fields(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_ru": "До 15 мая",
                "full_uz": "15-maygacha",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "До 15 мая"
        assert result.reason_uz == "15-maygacha"
