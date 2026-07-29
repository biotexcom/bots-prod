"""AnalysisService — cancel_date, complete_treatment, GLOBAL STOP force-close."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from apps.potential.services.analysis_service import AnalysisService


@pytest.fixture
def service() -> AnalysisService:
    s = AnalysisService.__new__(AnalysisService)
    s._writer = AsyncMock()
    s._writer.append = AsyncMock(return_value=10)
    s._bulk = AsyncMock()
    s._program_type_writer = AsyncMock()
    return s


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
