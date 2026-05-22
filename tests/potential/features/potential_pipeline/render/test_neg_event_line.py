"""Tests for neg event track line rendering (S26)."""

from __future__ import annotations

from datetime import UTC, datetime

from potential.features.potential_pipeline.render.neg_event_line import (
    render_neg_event_line,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType


def _ev(
    *,
    event_type: EventType,
    payload: dict[str, object],
    created_at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=created_at or datetime(2026, 5, 14, tzinfo=UTC),
        created_by=42,
    )


class TestRenderNegEventLine:
    def test_stopped_coke(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "stopped_coke",
                "short_ru": "таблетки горькие",
                "short_uz": "tabletkalar achchiq",
                "coke_day": 7,
                "coke_total_days": 21,
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "💊" in line
        assert "14 мая" in line
        assert "7/21" in line
        assert "«таблетки горькие»" in line

    def test_period_cancelled(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "short_ru": "совет с мамой",
                "short_uz": "onasi bilan",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "🌙" in line
        assert "«совет с мамой»" in line

    def test_no_show(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "no_show",
                "short_ru": "ребёнок болеет",
                "short_uz": "bola kasal",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "🧪" in line

    def test_not_treated(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "not_treated",
                "short_ru": "бросила",
                "short_uz": "tashladi",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "🤒" in line

    def test_other_cancelled(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "other_cancelled",
                "short_ru": "передумала",
                "short_uz": "fikrini",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "🔖" in line

    def test_dif_skipped(self) -> None:
        ev = _ev(
            event_type=EventType.DIF_SKIPPED,
            payload={"short_ru": "побоялась укола", "short_uz": "ignadan qo'rqdi"},
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "💉" in line

    def test_not_flown(self) -> None:
        ev = _ev(
            event_type=EventType.NOT_FLOWN,
            payload={"short_ru": "мать заболела", "short_uz": "onasi kasal"},
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "✈️" in line

    def test_analysis_rejected(self) -> None:
        ev = _ev(
            event_type=EventType.ANALYSIS_RESULT,
            payload={
                "verdict": "rejected",
                "short_ru": "не подходит",
                "short_uz": "mos emas",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "🔴" in line
        assert "🧪" in line

    def test_doctor_reject(self) -> None:
        ev = _ev(
            event_type=EventType.CONTACT_REJECTED,
            payload={
                "reason_code": "doctor_reject",
                "short_ru": "ИМТ 36",
                "short_uz": "TVI 36",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "🔴" in line
        assert "🥼" in line

    def test_uz_language(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "stopped_coke",
                "short_ru": "бросила",
                "short_uz": "tashladi",
                "coke_day": 7,
                "coke_total_days": 21,
            },
        )
        line = render_neg_event_line(ev, lang="uz")
        assert "«tashladi»" in line

    def test_no_short_text_no_quotes(self) -> None:
        ev = _ev(
            event_type=EventType.DIF_SKIPPED,
            payload={},
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "«" not in line

    def test_fallback_to_full_ru_when_short_ru_empty(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_ru": "До 15 мая",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "«До 15 мая»" in line

    def test_fallback_to_full_uz_when_short_uz_empty(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_uz": "15-maygacha",
            },
        )
        line = render_neg_event_line(ev, lang="uz")
        assert "«15-maygacha»" in line

    def test_uz_falls_back_to_full_ru_when_only_full_ru(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_ru": "До 15 мая",
            },
        )
        line = render_neg_event_line(ev, lang="uz")
        assert "«До 15 мая»" in line

    def test_ru_falls_back_to_full_ru_not_full_uz(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_ru": "До 15 мая",
                "full_uz": "15-maygacha",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "«До 15 мая»" in line
