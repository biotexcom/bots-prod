"""PeriodService unit tests -- exercises all 6 methods with AsyncMock repos."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from apps.potential.models.enums import EventType, ReasonCode
from apps.potential.services.period_service import PeriodService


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
    import apps.potential.services.period_service as mod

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


async def test_start_coke(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    eid = await service.start_coke(
        contact_id=42,
        telegram_id=99,
        start_date=date(2026, 5, 13),
    )
    assert eid == 42
    writer.append.assert_awaited_once()
    kw = writer.append.await_args.kwargs
    assert kw["event_type"] == EventType.ACTION_SCHEDULED
    assert kw["payload"] == {
        "kind": "coke_course",
        "start_date": "2026-05-13",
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
        "full_ru": "",
        "full_uz": "",
        # F2-33: the payload gained the display flag.
        "important": False,
    }


async def test_reschedule_waiting_carries_the_brains_importance_override(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    # fix-6 Post-work (test-coverage review): the `important=` passthrough was
    # unverified — hardcoding it to None inside the service left every test
    # green. False + words present is the shape only an explicit brain call
    # produces (the legacy derivation would say True here).
    await service.reschedule_waiting(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        new_expected_date=date(2026, 4, 28),
        full_ru="перенос",
        full_uz="ko'chirish",
        important=False,
    )
    assert writer.append.await_args.kwargs["payload"]["important"] is False


async def test_cancel_waiting_period(
    service: PeriodService,
    writer: AsyncMock,
) -> None:
    await service.cancel_waiting_period(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="ошибка",
        full_uz="xato",
    )
    kw = writer.append.await_args.kwargs
    assert kw["event_type"] == EventType.ACTION_CANCELLED
    assert kw["payload"] == {
        "previous_event_id": 7,
        "reason_code": ReasonCode.PERIOD_CANCELLED.value,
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
        end_date=date(2026, 5, 12),
    )
    kw = writer.append.await_args.kwargs
    assert kw["contact_id"] == 42
    assert kw["event_type"] == EventType.ACTION_COMPLETED
    assert kw["payload"] == {
        "previous_event_id": 9,
        "reason_code": ReasonCode.COKE_COURSE_FINISHED.value,
        "end_date": "2026-05-12",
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
        stop_date=date(2026, 5, 10),
        full_ru="побочки",
        full_uz="yon ta'sirlar",
    )
    kw = writer.append.await_args.kwargs
    assert kw["contact_id"] == 42
    assert kw["event_type"] == EventType.ACTION_CANCELLED
    assert kw["payload"] == {
        "previous_event_id": 9,
        "reason_code": ReasonCode.STOPPED_COKE.value,
        "stop_date": "2026-05-10",
        "full_ru": "побочки",
        "full_uz": "yon ta'sirlar",
    }
    assert kw["created_by"] == 99
