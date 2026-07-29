"""AnalysisService unit tests -- exact payload-shape assertions per method."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from apps.potential.common.action_payload import ManagerReason
from apps.potential.models.enums import EventType, ReasonCode
from apps.potential.services.analysis_service import AnalysisService


@pytest.fixture
def writer() -> AsyncMock:
    m = AsyncMock()
    m.append = AsyncMock(return_value=42)
    return m


@pytest.fixture
def bulk() -> AsyncMock:
    m = AsyncMock()
    m.append_many = AsyncMock(return_value=[42, 43])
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


async def test_record_verdict_treatment_writes_two_events_in_order(
    service: AnalysisService,
    bulk: AsyncMock,
) -> None:
    """PM-S5-2: ANALYSIS_RESULT MUST come BEFORE ACTION_SCHEDULED(treatment)."""
    ids = await service.record_verdict_treatment(
        contact_id=1,
        telegram_id=100,
        previous_analysis_event_id=8,
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
        full_ru="гонорея",
        full_uz="gonoreya",
    )
    assert ids == (42, 43)
    bulk.append_many.assert_awaited_once_with(
        [
            {
                "contact_id": 1,
                "event_type": EventType.ANALYSIS_RESULT.value,
                "payload": {
                    "previous_event_id": 8,
                    "verdict": "treatment_needed",
                    "full_ru": "гонорея",
                    "full_uz": "gonoreya",
                    "original_lang": "ru",
                    "normalized_by_llm": True,
                },
                "created_by": 100,
            },
            {
                "contact_id": 1,
                "event_type": EventType.ACTION_SCHEDULED.value,
                "payload": {
                    "kind": "treatment",
                    "full_ru": "гонорея",
                    "full_uz": "gonoreya",
                    "end_date": "2026-05-02",
                    "original_lang": "ru",
                    "normalized_by_llm": True,
                },
                "created_by": 100,
            },
        ],
    )


async def test_prolong_treatment(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.prolong_treatment(
        contact_id=1,
        telegram_id=100,
        previous_event_id=10,
        original_lang="uz",
        normalized_by_llm=True,
        new_end_date=date(2026, 5, 15),
        reason=ManagerReason(
            full_ru="ещё неделя",
            full_uz="yana 1 hafta",
            # fix-6 T5: «📅 Продлить» moves the treatment end date, so the
            # brain's materiality flag rides it like any reschedule.
            important=True,
        ),
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_EXTENDED,
        payload={
            "previous_event_id": 10,
            "new_end_date": "2026-05-15",
            "full_ru": "ещё неделя",
            "full_uz": "yana 1 hafta",
            # F2-33: the payload gained the display flag.
            "important": True,
            "original_lang": "uz",
            "normalized_by_llm": True,
        },
        created_by=100,
    )


async def test_cancel_treatment_not_treated(
    service: AnalysisService,
    writer: AsyncMock,
) -> None:
    eid = await service.cancel_treatment_not_treated(
        contact_id=1,
        telegram_id=100,
        previous_event_id=10,
        cancel_date=date(2026, 6, 15),
        original_lang="ru",
        normalized_by_llm=False,
        full_ru="не пошла в аптеку",
        full_uz="dorixonaga bormagan",
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_CANCELLED,
        payload={
            "previous_event_id": 10,
            "reason_code": ReasonCode.NOT_TREATED.value,
            "cancel_date": "2026-06-15",
            "full_ru": "не пошла в аптеку",
            "full_uz": "dorixonaga bormagan",
            "original_lang": "ru",
            "normalized_by_llm": False,
        },
        created_by=100,
    )


async def test_set_program_type_calls_writer_and_logs(
    service: AnalysisService,
    program_type_writer: AsyncMock,
) -> None:
    program_type_writer.set_program_type = AsyncMock(return_value=True)
    updated = await service.set_program_type(
        contact_id=42,
        telegram_id=99,
        program_type="surrogate_donor",
    )
    assert updated is True
    program_type_writer.set_program_type.assert_awaited_once_with(
        42,
        "surrogate_donor",
    )


async def test_set_program_type_returns_false_when_already_set(
    service: AnalysisService,
    program_type_writer: AsyncMock,
) -> None:
    program_type_writer.set_program_type = AsyncMock(return_value=False)
    updated = await service.set_program_type(
        contact_id=42,
        telegram_id=99,
        program_type="surrogate",
    )
    assert updated is False


async def test_set_program_type_rejects_invalid_value(
    service: AnalysisService,
    program_type_writer: AsyncMock,
) -> None:
    with pytest.raises(ValueError):
        await service.set_program_type(
            contact_id=42,
            telegram_id=99,
            program_type="invalid",
        )
    program_type_writer.set_program_type.assert_not_awaited()


async def test_record_conveyor_treatment_writes_single_stamped_event(
    service: AnalysisService,
    bulk: AsyncMock,
) -> None:
    """ф6 GRILL-9: ONE ACTION_SCHEDULED stamped to the plan step — no legacy pair."""
    eid = await service.record_conveyor_treatment(
        contact_id=1,
        telegram_id=100,
        verdict_event_id=5,
        plan_step=2,
        original_lang="ru",
        normalized_by_llm=True,
        treatment_end_date=date(2026, 5, 2),
        full_ru="железо",
        full_uz="temir",
    )
    assert eid == 42
    bulk.append_many.assert_awaited_once_with(
        [
            {
                "contact_id": 1,
                "event_type": EventType.ACTION_SCHEDULED.value,
                "payload": {
                    "kind": "treatment",
                    "full_ru": "железо",
                    "full_uz": "temir",
                    "end_date": "2026-05-02",
                    "original_lang": "ru",
                    "normalized_by_llm": True,
                    "verdict_event_id": 5,
                    "plan_step": 2,
                },
                "created_by": 100,
            },
        ],
    )
