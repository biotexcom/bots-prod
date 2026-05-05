"""AnalysisService.record_donor_verdict — payload assertions (S15a)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from potential.models.enums import EventType
from potential.services.analysis_service import AnalysisService


@pytest.fixture
def writer() -> AsyncMock:
    m = AsyncMock()
    m.append = AsyncMock(return_value=50)
    return m


@pytest.fixture
def bulk() -> AsyncMock:
    m = AsyncMock()
    m.append_many = AsyncMock(return_value=[50, 51])
    return m


@pytest.fixture
def program_type_writer() -> AsyncMock:
    m = AsyncMock()
    m.set_program_type = AsyncMock(return_value=True)
    return m


@pytest.fixture
def service(
    writer: AsyncMock,
    bulk: AsyncMock,
    program_type_writer: AsyncMock,
) -> AnalysisService:
    return AnalysisService(
        writer=writer, bulk=bulk, program_type_writer=program_type_writer,
    )


async def test_record_donor_verdict_ok(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.record_donor_verdict(
        contact_id=1,
        telegram_id=100,
        previous_event_id=42,
        verdict="ok",
        donor_expected_at=date(2026, 5, 22),
    )
    assert eid == 50
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ANALYSIS_DONOR_RESULT,
        payload={
            "previous_event_id": 42,
            "verdict": "ok",
            "donor_expected_at": "2026-05-22",
        },
        created_by=100,
    )


async def test_record_donor_verdict_rejected(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.record_donor_verdict(
        contact_id=1,
        telegram_id=100,
        previous_event_id=42,
        verdict="rejected",
        donor_expected_at=date(2026, 5, 22),
        short_ru="Низкий АМГ",
        short_uz="Past AMG",
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="АМГ ниже нормы",
        full_uz="AMG normadan past",
    )
    assert eid == 50
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ANALYSIS_DONOR_RESULT,
        payload={
            "previous_event_id": 42,
            "verdict": "rejected",
            "donor_expected_at": "2026-05-22",
            "short_ru": "Низкий АМГ",
            "short_uz": "Past AMG",
            "full_ru": "АМГ ниже нормы",
            "full_uz": "AMG normadan past",
            "original_lang": "ru",
            "normalized_by_llm": True,
        },
        created_by=100,
    )
