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
                "full_ru": "таблетки горькие",
                "full_uz": "tabletkalar achchiq",
                "coke_day": 7,
                "coke_total_days": 21,
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "💊" in line
        assert "14 мая" in line
        assert "7/21" in line
        assert "<blockquote expandable>таблетки горькие</blockquote>" in line

    def test_period_cancelled(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_ru": "совет с мамой",
                "full_uz": "onasi bilan",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "🌙" in line
        assert "<blockquote expandable>совет с мамой</blockquote>" in line

    def test_no_show(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "no_show",
                "full_ru": "ребёнок болеет",
                "full_uz": "bola kasal",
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
                "full_ru": "бросила",
                "full_uz": "tashladi",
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
                "full_ru": "передумала",
                "full_uz": "fikrini",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "🔖" in line

    def test_dif_skipped(self) -> None:
        ev = _ev(
            event_type=EventType.DIF_SKIPPED,
            payload={"full_ru": "побоялась укола", "full_uz": "ignadan qo'rqdi"},
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "💉" in line

    def test_not_flown(self) -> None:
        ev = _ev(
            event_type=EventType.NOT_FLOWN,
            payload={"full_ru": "мать заболела", "full_uz": "onasi kasal"},
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "❌" in line
        assert "✈️" in line

    def test_analysis_rejected(self) -> None:
        ev = _ev(
            event_type=EventType.ANALYSIS_RESULT,
            payload={
                "verdict": "rejected",
                "full_ru": "не подходит",
                "full_uz": "mos emas",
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
                "full_ru": "ИМТ 36",
                "full_uz": "TVI 36",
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
                "full_ru": "бросила",
                "full_uz": "tashladi",
                "coke_day": 7,
                "coke_total_days": 21,
            },
        )
        line = render_neg_event_line(ev, lang="uz")
        assert "<blockquote expandable>tashladi</blockquote>" in line

    def test_no_short_text_no_quotes(self) -> None:
        ev = _ev(
            event_type=EventType.DIF_SKIPPED,
            payload={},
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "<blockquote expandable>" not in line

    def test_fallback_to_full_ru_when_short_ru_empty(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_ru": "До 15 мая",
            },
        )
        line = render_neg_event_line(ev, lang="ru")
        assert "<blockquote expandable>До 15 мая</blockquote>" in line

    def test_fallback_to_full_uz_when_short_uz_empty(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_uz": "15-maygacha",
            },
        )
        line = render_neg_event_line(ev, lang="uz")
        assert "<blockquote expandable>15-maygacha</blockquote>" in line

    def test_uz_falls_back_to_full_ru_when_only_full_ru(self) -> None:
        ev = _ev(
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "period_cancelled",
                "full_ru": "До 15 мая",
            },
        )
        line = render_neg_event_line(ev, lang="uz")
        assert "<blockquote expandable>До 15 мая</blockquote>" in line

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
        assert "<blockquote expandable>До 15 мая</blockquote>" in line
