"""S41 — AnalysisService method tests for Bugs 8, 12, 13."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from potential.services.analysis_service import AnalysisService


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
        short_ru="Не пришла",
        short_uz="Kelmadi",
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="Не пришла на прием",
        full_uz="Qabulga kelmadi",
    )
    assert eid == 10
    payload = service._writer.append.call_args[1]["payload"]
    assert payload["cancel_date"] == "2026-06-15"
    assert payload["reason_code"] == "no_show"
