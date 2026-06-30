"""AnalysisService.record_donor_verdict — payload assertions (S15a)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from apps.potential.models.enums import EventType
from apps.potential.services.analysis_service import AnalysisService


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
        writer=writer,
        bulk=bulk,
        program_type_writer=program_type_writer,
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
            "full_ru": "АМГ ниже нормы",
            "full_uz": "AMG normadan past",
            "original_lang": "ru",
            "normalized_by_llm": True,
        },
        created_by=100,
    )


# ---------- B5: apply_donor_ok_program (smart-normalizer Part B) ----------


@pytest.mark.parametrize(
    ("current", "expected_write"),
    [
        ("surrogate", "surrogate_donor"),
        ("surrogate_donor", "surrogate_donor"),
        (None, "surrogate_donor"),
    ],
)
async def test_apply_donor_ok_program_writes_surrogate_donor(
    service: AnalysisService,
    program_type_writer: AsyncMock,
    current: str | None,
    expected_write: str,
) -> None:
    program_type_writer.get_program_type = AsyncMock(return_value=current)

    await service.apply_donor_ok_program(contact_id=1, telegram_id=100)

    program_type_writer.set_program_type.assert_awaited_once_with(1, expected_write)


async def test_apply_donor_ok_program_keeps_pure_donor(
    service: AnalysisService,
    program_type_writer: AsyncMock,
) -> None:
    program_type_writer.get_program_type = AsyncMock(return_value="donor")

    await service.apply_donor_ok_program(contact_id=1, telegram_id=100)

    program_type_writer.set_program_type.assert_not_awaited()
