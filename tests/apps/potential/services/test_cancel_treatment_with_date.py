"""Bug 3 (9b) — treatment-cancel persists + renders the picked cancel_date."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock

import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.analysis_service import AnalysisService
from apps.potential.services.track_state.compute_treatment import compute_treatment


@pytest.fixture
def service() -> AnalysisService:
    s = AnalysisService.__new__(AnalysisService)
    s._writer = AsyncMock()
    s._writer.append = AsyncMock(return_value=10)
    s._bulk = AsyncMock()
    s._program_type_writer = AsyncMock()
    return s


async def test_cancel_treatment_not_treated_includes_cancel_date(
    service: AnalysisService,
) -> None:
    eid = await service.cancel_treatment_not_treated(
        contact_id=1,
        telegram_id=99,
        previous_event_id=5,
        cancel_date=date(2026, 6, 15),
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="Бросила лечение",
        full_uz="Davolanishni tashladi",
    )
    assert eid == 10
    payload = service._writer.append.call_args[1]["payload"]  # type: ignore[attr-defined]
    assert payload["cancel_date"] == "2026-06-15"
    assert payload["reason_code"] == "not_treated"


def _ev(
    event_type: EventType,
    payload: dict[str, object],
    *,
    ev_id: int = 1,
    created_at: datetime | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=100,
        event_type=event_type,
        payload=payload,
        created_at=created_at or datetime(2026, 6, 10, tzinfo=UTC),
        created_by=1,
    )


def test_compute_treatment_closed_at_uses_cancel_date() -> None:
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24", "full_ru": "X"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {
                "reason_code": "not_treated",
                "cancel_date": "2026-06-15",
                "full_ru": "Бросила",
            },
            ev_id=2,
            # created_at differs from cancel_date — the picked date must win.
            created_at=datetime(2026, 6, 20, tzinfo=UTC),
        ),
    ]
    result = compute_treatment(events, now=date(2026, 6, 20))
    assert result.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert result.closed_at == date(2026, 6, 15)


def test_compute_treatment_closed_at_falls_back_to_created_at() -> None:
    # Old events (pre-Bug-3) without cancel_date keep the created_at close date.
    events = [
        _ev(
            EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-24", "full_ru": "X"},
            ev_id=1,
        ),
        _ev(
            EventType.ACTION_CANCELLED,
            {"reason_code": "not_treated", "full_ru": "Бросила"},
            ev_id=2,
            created_at=datetime(2026, 6, 20, tzinfo=UTC),
        ),
    ]
    result = compute_treatment(events, now=date(2026, 6, 20))
    assert result.closed_at == date(2026, 6, 20)
