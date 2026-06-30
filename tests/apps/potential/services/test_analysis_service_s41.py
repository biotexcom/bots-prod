"""AnalysisService — cancel_date, complete_treatment, GLOBAL STOP force-close."""

from __future__ import annotations

from datetime import date
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.potential.models.enums import TrackBStageKind, TrackStateKind
from apps.potential.services.analysis_service import AnalysisService


@pytest.fixture
def service() -> AnalysisService:
    s = AnalysisService.__new__(AnalysisService)
    s._writer = AsyncMock()
    s._writer.append = AsyncMock(return_value=10)
    s._bulk = AsyncMock()
    s._program_type_writer = AsyncMock()
    return s


async def test_cancel_analyses_no_show_includes_cancel_date(
    service: AnalysisService,
) -> None:
    eid = await service.cancel_analyses_no_show(
        contact_id=1,
        telegram_id=99,
        previous_event_id=5,
        cancel_date=date(2026, 6, 15),
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="Не пришла на прием",
        full_uz="Qabulga kelmadi",
    )
    assert eid == 10
    payload = service._writer.append.call_args[1]["payload"]  # type: ignore[attr-defined]
    assert payload["cancel_date"] == "2026-06-15"
    assert payload["reason_code"] == "no_show"


async def test_complete_treatment_writes_event(
    service: AnalysisService,
) -> None:
    eid = await service.complete_treatment(
        contact_id=1,
        telegram_id=99,
        completion_date=date(2026, 7, 1),
    )
    assert eid == 10
    call_kw = service._writer.append.call_args[1]  # type: ignore[attr-defined]
    assert call_kw["event_type"].value == "action_cancelled"
    payload = call_kw["payload"]
    assert payload["reason_code"] == "treatment_completed"
    assert payload["completion_date"] == "2026-07-01"


def _mock_card(
    *,
    period_waiting: bool = False,
    coke_active: bool = False,
    treatment_active: bool = False,
    other_active: bool = False,
    dif_rescheduled: bool = False,
    flight_rescheduled: bool = False,
) -> MagicMock:
    card = MagicMock()
    card.period.kind = "waiting" if period_waiting else "empty"
    card.period.full_ru = "Период full ru"
    card.period.full_uz = "Davr full uz"
    card.coke.kind = "active" if coke_active else "empty"
    card.coke.full_ru = "Кока full ru"
    card.coke.full_uz = "Koka full uz"
    card.treatment.kind = (
        TrackBStageKind.ACTIVE if treatment_active else TrackBStageKind.EMPTY
    )
    card.treatment.full_ru = "Лечение full ru"
    card.treatment.full_uz = "Davolanish full uz"
    card.track_c.kind = (
        TrackStateKind.OTHER_ACTIVE if other_active else TrackStateKind.EMPTY
    )
    card.track_c.full_ru = "Другое full ru"
    card.track_c.full_uz = "Boshqa full uz"
    card.track_d.dif_phase = "rescheduled" if dif_rescheduled else "empty"
    card.track_d.dif_full_ru = "ДИФ full ru"
    card.track_d.dif_full_uz = "DIF full uz"
    card.track_d.flight_phase = "rescheduled" if flight_rescheduled else "empty"
    card.track_d.flight_full_ru = "Рейс full ru"
    card.track_d.flight_full_uz = "Reys full uz"
    return card


async def test_global_stop_no_active_tracks_writes_2_events(
    service: AnalysisService,
) -> None:
    service._bulk.append_many = AsyncMock(return_value=[30, 31])  # type: ignore[method-assign]
    card = _mock_card()
    await service.global_stop_on_doctor_rejection(
        contact_id=100,
        telegram_id=1,
        rejection_date=date(2026, 6, 10),
        full_ru="ИМТ 36",
        full_uz="BMI 36",
        doctor_event_id=5,
        card=card,
    )
    events = service._bulk.append_many.call_args[0][0]
    assert len(events) == 2
    assert events[0]["event_type"] == "analysis_result"
    assert events[1]["event_type"] == "contact_rejected"


async def test_global_stop_all_tracks_active_writes_8_events(
    service: AnalysisService,
) -> None:
    service._bulk.append_many = AsyncMock(return_value=list(range(30, 38)))  # type: ignore[method-assign]
    card = _mock_card(
        period_waiting=True,
        coke_active=True,
        treatment_active=True,
        other_active=True,
        dif_rescheduled=True,
        flight_rescheduled=True,
    )
    await service.global_stop_on_doctor_rejection(
        contact_id=100,
        telegram_id=1,
        rejection_date=date(2026, 6, 10),
        full_ru="ИМТ 36",
        full_uz="BMI 36",
        doctor_event_id=5,
        card=card,
    )
    events = service._bulk.append_many.call_args[0][0]
    assert len(events) == 8


async def test_global_stop_preserves_expandable_text(
    service: AnalysisService,
) -> None:
    service._bulk.append_many = AsyncMock(return_value=[30, 31, 32])  # type: ignore[method-assign]
    card = _mock_card(period_waiting=True)
    await service.global_stop_on_doctor_rejection(
        contact_id=100,
        telegram_id=1,
        rejection_date=date(2026, 6, 10),
        full_ru="ИМТ 36",
        full_uz="BMI 36",
        doctor_event_id=5,
        card=card,
    )
    events = service._bulk.append_many.call_args[0][0]
    period_event = events[2]
    assert period_event["payload"]["full_ru"] == "Период full ru"
    assert period_event["payload"]["full_uz"] == "Davr full uz"


async def _call_global_stop(
    service: AnalysisService,
    card: MagicMock,
) -> list[dict[str, Any]]:
    service._bulk.append_many = AsyncMock(return_value=list(range(30, 40)))  # type: ignore[method-assign]
    await service.global_stop_on_doctor_rejection(
        contact_id=100,
        telegram_id=1,
        rejection_date=date(2026, 6, 10),
        full_ru="ИМТ 36",
        full_uz="BMI 36",
        doctor_event_id=5,
        card=card,
    )
    return service._bulk.append_many.call_args[0][0]  # type: ignore[no-any-return]


async def test_global_stop_period_event(
    service: AnalysisService,
) -> None:
    events = await _call_global_stop(service, _mock_card(period_waiting=True))
    ev = events[2]
    assert ev["event_type"] == "action_cancelled"
    assert ev["payload"]["reason_code"] == "period_cancelled"
    assert ev["payload"]["cancel_date"] == "2026-06-10"
    assert ev["payload"]["full_ru"] == "Период full ru"


async def test_global_stop_coke_event(
    service: AnalysisService,
) -> None:
    events = await _call_global_stop(service, _mock_card(coke_active=True))
    ev = events[2]
    assert ev["event_type"] == "action_cancelled"
    assert ev["payload"]["reason_code"] == "stopped_coke"
    assert ev["payload"]["stop_date"] == "2026-06-10"
    assert ev["payload"]["full_ru"] == "Кока full ru"


async def test_global_stop_treatment_event(
    service: AnalysisService,
) -> None:
    events = await _call_global_stop(
        service,
        _mock_card(treatment_active=True),
    )
    ev = events[2]
    assert ev["event_type"] == "action_cancelled"
    assert ev["payload"]["reason_code"] == "not_treated"
    assert ev["payload"]["cancel_date"] == "2026-06-10"
    assert ev["payload"]["full_ru"] == "Лечение full ru"
    assert ev["payload"]["full_uz"] == "Davolanish full uz"


async def test_global_stop_other_event(
    service: AnalysisService,
) -> None:
    events = await _call_global_stop(service, _mock_card(other_active=True))
    ev = events[2]
    assert ev["event_type"] == "action_cancelled"
    assert ev["payload"]["reason_code"] == "other_cancelled"
    assert ev["payload"]["full_ru"] == "Другое full ru"


async def test_global_stop_dif_event(
    service: AnalysisService,
) -> None:
    events = await _call_global_stop(
        service,
        _mock_card(dif_rescheduled=True),
    )
    ev = events[2]
    assert ev["event_type"] == "dif_skipped"
    assert ev["payload"]["skip_date"] == "2026-06-10"
    assert ev["payload"]["full_ru"] == "ДИФ full ru"


async def test_global_stop_flight_event(
    service: AnalysisService,
) -> None:
    events = await _call_global_stop(
        service,
        _mock_card(flight_rescheduled=True),
    )
    ev = events[2]
    assert ev["event_type"] == "not_flown"
    assert ev["payload"]["not_flown_date"] == "2026-06-10"
    assert ev["payload"]["full_ru"] == "Рейс full ru"
