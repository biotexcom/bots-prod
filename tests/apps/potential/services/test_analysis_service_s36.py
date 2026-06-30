"""tests/potential/services/test_analysis_service_s36.py — S36 new methods."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.potential.services.analysis_service import AnalysisService


@pytest.fixture
def service() -> AnalysisService:
    return AnalysisService(
        writer=AsyncMock(), bulk=AsyncMock(), program_type_writer=AsyncMock()
    )


async def test_save_doctor_1st_appointment(service: AnalysisService) -> None:
    writer = service._writer
    assert isinstance(writer, AsyncMock)
    writer.append.return_value = 10
    eid = await service.save_doctor_1st_appointment(
        contact_id=100,
        telegram_id=1,
        scheduled_date=date(2026, 6, 10),
    )
    assert eid == 10
    writer.append.assert_called_once()
    payload = writer.append.call_args[1]["payload"]
    assert payload["kind"] == "doctor_1st"
    assert payload["scheduled_date"] == "2026-06-10"


async def test_save_doctor_2nd_appointment(service: AnalysisService) -> None:
    writer = service._writer
    assert isinstance(writer, AsyncMock)
    writer.append.return_value = 20
    eid = await service.save_doctor_2nd_appointment(
        contact_id=100,
        telegram_id=1,
        scheduled_date=date(2026, 7, 20),
    )
    assert eid == 20
    writer.append.assert_called_once()
    payload = writer.append.call_args[1]["payload"]
    assert payload["kind"] == "doctor_2nd"
    assert payload["scheduled_date"] == "2026-07-20"


async def test_global_stop_writes_closure_events(service: AnalysisService) -> None:
    bulk = service._bulk
    assert isinstance(bulk, AsyncMock)
    bulk.append_many.return_value = [30, 31]
    card = MagicMock()
    card.period.kind = "empty"
    card.coke.kind = "empty"
    card.treatment.kind = "empty"
    card.track_c.kind = "empty"
    card.track_d.dif_phase = "empty"
    card.track_d.flight_phase = "empty"
    await service.global_stop_on_doctor_rejection(
        contact_id=100,
        telegram_id=1,
        rejection_date=date(2026, 6, 10),
        full_ru="ИМТ 36",
        full_uz="BMI 36",
        doctor_event_id=5,
        card=card,
    )
    bulk.append_many.assert_called_once()
    events = bulk.append_many.call_args[0][0]
    assert len(events) >= 2
    assert events[0]["event_type"] == "analysis_result"
    assert events[0]["payload"]["verdict"] == "rejected"
    assert events[1]["event_type"] == "contact_rejected"
