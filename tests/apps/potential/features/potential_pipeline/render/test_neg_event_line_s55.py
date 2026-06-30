"""S55 bugfix 3 — neg_event_line coke counter via CokeState, not payload."""

from __future__ import annotations

from datetime import UTC, datetime

from apps.potential.features.potential_pipeline.render.neg_event_line import (
    render_neg_event_line,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.models.period_enums import CokeKind
from apps.potential.models.track_state import CokeState


def _ev(payload: dict[str, object]) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=100,
        event_type=EventType.ACTION_CANCELLED,
        payload={"reason_code": "stopped_coke", **payload},
        created_at=datetime(2026, 5, 27, tzinfo=UTC),
        created_by=42,
    )


class TestNegEventLineCoke:
    def test_coke_counter_from_state(self) -> None:
        ev = _ev({"full_ru": "бросила"})
        coke = CokeState(kind=CokeKind.STOPPED, coke_total_days=7, extension_count=0)
        line = render_neg_event_line(ev, lang="ru", coke=coke)
        assert "7/21" in line

    def test_coke_none_no_counter(self) -> None:
        ev = _ev({"full_ru": "бросила"})
        line = render_neg_event_line(ev, lang="ru", coke=None)
        assert "/21" not in line

    def test_coke_extended_counter(self) -> None:
        ev = _ev({"full_ru": "бросила"})
        coke = CokeState(kind=CokeKind.STOPPED, coke_total_days=30, extension_count=1)
        line = render_neg_event_line(ev, lang="ru", coke=coke)
        assert "30/42" in line

    def test_non_coke_event_ignores_coke_param(self) -> None:
        ev = CandidateEvent(
            id=1,
            contact_id=100,
            event_type=EventType.ACTION_CANCELLED,
            payload={"reason_code": "period_cancelled", "full_ru": "текст"},
            created_at=datetime(2026, 5, 27, tzinfo=UTC),
            created_by=42,
        )
        coke = CokeState(kind=CokeKind.STOPPED, coke_total_days=7)
        line = render_neg_event_line(ev, lang="ru", coke=coke)
        assert "7/21" not in line
