"""PeriodService unit tests -- exercises all 6 methods with AsyncMock repos."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from potential.models.enums import EventType, ReasonCode
from potential.services.period_service import PeriodService


@pytest.fixture
def writer() -> AsyncMock:
    m = AsyncMock()
    m.append = AsyncMock(return_value=42)
    return m


@pytest.fixture
def bulk() -> AsyncMock:
    m = AsyncMock()
    m.complete_and_schedule = AsyncMock(return_value=(43, 44))
    return m


@pytest.fixture
def service(writer: AsyncMock, bulk: AsyncMock) -> PeriodService:
    return PeriodService(writer=writer, bulk=bulk)


async def test_save_waiting_period(service: PeriodService, writer: AsyncMock) -> None:
    eid = await service.save_waiting_period(
        contact_id=42,
        telegram_id=99,
        expected_date=date(2026, 4, 25),
    )
    assert eid == 42
    writer.append.assert_awaited_once()
    kwargs = writer.append.await_args.kwargs
    assert kwargs["contact_id"] == 42
    assert kwargs["event_type"] == EventType.ACTION_SCHEDULED
    assert kwargs["payload"] == {
        "kind": "period_waiting",
        "expected_date": "2026-04-25",
    }
    assert kwargs["created_by"] == 99


async def test_save_waiting_period_uses_business_tz(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    """PM-S4-10: service blindly isoformats the arg-provided date (business TZ
    contract is upstream). Patching `business_today` MUST NOT affect stored
    value when caller explicitly passes a date."""
    import potential.services.period_service as mod

    def fake_business_today() -> date:
        return date(2099, 1, 1)

    monkey = pytest.MonkeyPatch()
    monkey.setattr(mod, "business_today", fake_business_today, raising=False)
    try:
        await service.save_waiting_period(
            contact_id=42,
            telegram_id=99,
            expected_date=date(2026, 4, 30),
        )
        assert (
            writer.append.await_args.kwargs["payload"]["expected_date"] == "2026-04-30"
        )
    finally:
        monkey.undo()


async def test_start_coke_from_waiting(
    service: PeriodService,
    bulk: AsyncMock,
) -> None:
    completed, scheduled = await service.start_coke_from_waiting(
        contact_id=42,
        telegram_id=99,
        previous_waiting_event_id=7,
        start_date=date(2026, 4, 25),
    )
    assert (completed, scheduled) == (43, 44)
    bulk.complete_and_schedule.assert_awaited_once()
    kw = bulk.complete_and_schedule.await_args.kwargs
    assert kw["completed_event_type"] == EventType.ACTION_COMPLETED
    assert kw["completed_payload"] == {
        "previous_event_id": 7,
        "reason_code": ReasonCode.PERIOD_STARTED.value,
    }
    assert kw["scheduled_event_type"] == EventType.ACTION_SCHEDULED
    assert kw["scheduled_payload"] == {
        "kind": "coke_course",
        "start_date": "2026-04-25",
    }


async def test_reschedule_waiting(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    await service.reschedule_waiting(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        new_expected_date=date(2026, 4, 28),
    )
    kw = writer.append.await_args.kwargs
    assert kw["event_type"] == EventType.ACTION_EXTENDED
    assert kw["payload"] == {
        "previous_event_id": 7,
        "new_expected_date": "2026-04-28",
    }


async def test_cancel_waiting_period(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    await service.cancel_waiting_period(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        reason_ru="ошибка",
        reason_uz="xato",
        original_lang="ru",
        normalized_by_llm=True,
    )
    kw = writer.append.await_args.kwargs
    assert kw["event_type"] == EventType.ACTION_CANCELLED
    assert kw["payload"] == {
        "previous_event_id": 7,
        "reason_code": ReasonCode.PERIOD_CANCELLED.value,
        "reason_ru": "ошибка",
        "reason_uz": "xato",
        "short_ru": "ошибка",
        "short_uz": "xato",
        "full_ru": "ошибка",
        "full_uz": "xato",
        "original_lang": "ru",
        "normalized_by_llm": True,
    }


async def test_finish_coke(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    await service.finish_coke(
        contact_id=42,
        telegram_id=99,
        previous_event_id=9,
    )
    kw = writer.append.await_args.kwargs
    assert kw["contact_id"] == 42
    assert kw["event_type"] == EventType.ACTION_COMPLETED
    assert kw["payload"] == {
        "previous_event_id": 9,
        "reason_code": ReasonCode.COKE_COURSE_FINISHED.value,
    }
    assert kw["created_by"] == 99


async def test_stop_coke(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    await service.stop_coke(
        contact_id=42,
        telegram_id=99,
        previous_event_id=9,
        reason_ru="побочки",
        reason_uz="yon ta'sirlar",
        original_lang="ru",
        normalized_by_llm=True,
    )
    kw = writer.append.await_args.kwargs
    assert kw["contact_id"] == 42
    assert kw["event_type"] == EventType.ACTION_CANCELLED
    assert kw["payload"] == {
        "previous_event_id": 9,
        "reason_code": ReasonCode.STOPPED_COKE.value,
        "reason_ru": "побочки",
        "reason_uz": "yon ta'sirlar",
        "short_ru": "побочки",
        "short_uz": "yon ta'sirlar",
        "full_ru": "побочки",
        "full_uz": "yon ta'sirlar",
        "original_lang": "ru",
        "normalized_by_llm": True,
    }
    assert kw["created_by"] == 99
