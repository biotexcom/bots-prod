"""Tests for extended negative event detection (S26)."""

from __future__ import annotations

from datetime import UTC, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.history_suggestion import (
    build_negative_event_suggestion,
    find_last_negative_event,
)


def _make_event(
    *,
    id_: int = 1,
    event_type: EventType,
    payload: dict[str, object] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=100,
        event_type=event_type,
        payload=payload or {},
        created_at=datetime(2026, 5, 10, tzinfo=UTC),
        created_by=42,
    )


class TestExtendedNegativeEventDetection:
    def test_stopped_coke_is_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "stopped_coke",
                "short_ru": "бросила коки",
                "short_uz": "kokni tashladi",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "бросила коки"

    def test_period_cancelled_is_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "short_ru": "совет с мамой",
                "short_uz": "onasi bilan maslahat",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "совет с мамой"

    def test_no_show_is_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "no_show",
                "short_ru": "ребёнок болеет",
                "short_uz": "bola kasal",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None

    def test_other_cancelled_is_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "other_cancelled",
                "short_ru": "передумала",
                "short_uz": "fikrini o'zgartirdi",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None

    def test_doctor_reject_is_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.CONTACT_REJECTED,
            payload={
                "reason_code": "doctor_reject",
                "short_ru": "ИМТ 36",
                "short_uz": "TVI 36",
            },
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "ИМТ 36"

    def test_success_events_not_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.ACTION_COMPLETED,
            payload={"reason_code": "period_started"},
        )
        assert build_negative_event_suggestion([ev]) is None

    def test_unknown_cancelled_reason_not_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.ACTION_CANCELLED,
            payload={"reason_code": "not_joined"},
        )
        assert build_negative_event_suggestion([ev]) is None

    def test_analysis_donor_rejected_is_negative(self) -> None:
        ev = _make_event(
            event_type=EventType.ANALYSIS_DONOR_RESULT,
            payload={"verdict": "rejected", "short_ru": "донор", "short_uz": "donor"},
        )
        result = build_negative_event_suggestion([ev])
        assert result is not None
        assert result.reason_ru == "донор"


class TestFindLastNegativeEvent:
    def test_returns_full_event(self) -> None:
        ok = _make_event(
            id_=1,
            event_type=EventType.ACTION_COMPLETED,
            payload={"reason_code": "period_started"},
        )
        neg = _make_event(
            id_=2,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "stopped_coke",
                "short_ru": "бросила",
                "short_uz": "tashladi",
            },
        )
        result = find_last_negative_event([ok, neg])
        assert result is not None
        assert result.id == 2

    def test_returns_none_when_no_negatives(self) -> None:
        ok = _make_event(
            id_=1,
            event_type=EventType.ACTION_COMPLETED,
            payload={"reason_code": "period_started"},
        )
        assert find_last_negative_event([ok]) is None

    def test_returns_latest_negative(self) -> None:
        neg1 = _make_event(
            id_=1,
            event_type=EventType.ACTION_CANCELLED,
            payload={"reason_code": "no_show", "short_ru": "a", "short_uz": "a"},
        )
        neg2 = _make_event(
            id_=2,
            event_type=EventType.ACTION_CANCELLED,
            payload={"reason_code": "stopped_coke", "short_ru": "b", "short_uz": "b"},
        )
        result = find_last_negative_event([neg1, neg2])
        assert result is not None
        assert result.id == 2

    def test_contact_rejected_wins_over_later_action_cancelled(self) -> None:
        rejected = _make_event(
            id_=1,
            event_type=EventType.CONTACT_REJECTED,
            payload={"short_ru": "Камни в почках"},
        )
        cancelled = _make_event(
            id_=2,
            event_type=EventType.ACTION_CANCELLED,
            payload={"reason_code": "period_cancelled", "short_ru": "Месячные"},
        )
        result = find_last_negative_event([rejected, cancelled])
        assert result is not None
        assert result.event_type == EventType.CONTACT_REJECTED
