"""OtherService unit tests -- exercises all 4 methods with AsyncMock writer."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from apps.potential.models.enums import EventType, ReasonCode
from apps.potential.repositories.protocols import EventWriter
from apps.potential.services.other_service import OtherService


@pytest.fixture
def writer() -> AsyncMock:
    m = AsyncMock(spec=EventWriter)
    m.append = AsyncMock(return_value=42)
    return m


@pytest.fixture
def service(writer: AsyncMock) -> OtherService:
    return OtherService(writer=writer)


async def test_save_waiting_other(service: OtherService, writer: AsyncMock) -> None:
    eid = await service.save_waiting_other(
        contact_id=42,
        telegram_id=99,
        original_lang="ru",
        normalized_by_llm=True,
        end_date=date(2026, 5, 1),
        full_ru="отвезти к врачу",
        full_uz="shifokorga olib bormoq",
    )
    assert eid == 42
    writer.append.assert_awaited_once()
    kwargs = writer.append.await_args.kwargs
    assert kwargs["contact_id"] == 42
    assert kwargs["event_type"] == EventType.ACTION_SCHEDULED
    assert kwargs["payload"] == {
        "kind": "other",
        "full_ru": "отвезти к врачу",
        "full_uz": "shifokorga olib bormoq",
        "original_lang": "ru",
        "normalized_by_llm": True,
        "end_date": "2026-05-01",
    }
    assert kwargs["created_by"] == 99


async def test_save_waiting_other_lang_uz(
    service: OtherService,
    writer: AsyncMock,
) -> None:
    """Uzbek-source flow keeps source_lang in payload (history rendering)."""
    await service.save_waiting_other(
        contact_id=10,
        telegram_id=20,
        original_lang="uz",
        normalized_by_llm=False,
        end_date=date(2026, 6, 30),
    )
    payload = writer.append.await_args.kwargs["payload"]
    assert payload["original_lang"] == "uz"
    assert payload["normalized_by_llm"] is False
    assert payload["end_date"] == "2026-06-30"


async def test_complete_other(service: OtherService, writer: AsyncMock) -> None:
    eid = await service.complete_other(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
    )
    assert eid == 42
    kwargs = writer.append.await_args.kwargs
    assert kwargs["contact_id"] == 42
    assert kwargs["event_type"] == EventType.ACTION_COMPLETED
    assert kwargs["payload"] == {
        "previous_event_id": 7,
        "reason_code": ReasonCode.DONE.value,
    }
    assert kwargs["payload"]["reason_code"] == "done"
    assert kwargs["created_by"] == 99


async def test_reschedule_other(service: OtherService, writer: AsyncMock) -> None:
    eid = await service.reschedule_other(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        new_end_date=date(2026, 5, 15),
    )
    assert eid == 42
    kwargs = writer.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.ACTION_EXTENDED
    assert kwargs["payload"] == {
        "previous_event_id": 7,
        "new_end_date": "2026-05-15",
        "full_ru": "",
        "full_uz": "",
        # F2-33: the payload gained the display flag.
        "important": False,
    }


async def test_reschedule_other_carries_the_brains_importance_override(
    service: OtherService, writer: AsyncMock
) -> None:
    # fix-6 Post-work (test-coverage review): same as the period sibling — the
    # explicit override must reach the payload, not be re-derived from text.
    await service.reschedule_other(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        new_end_date=date(2026, 5, 15),
        full_ru="перенос",
        full_uz="ko'chirish",
        important=False,
    )
    assert writer.append.await_args.kwargs["payload"]["important"] is False


async def test_cancel_other(service: OtherService, writer: AsyncMock) -> None:
    eid = await service.cancel_other(
        contact_id=42,
        telegram_id=99,
        previous_event_id=7,
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="передумала",
        full_uz="fikrim o'zgardi",
    )
    assert eid == 42
    kwargs = writer.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.ACTION_CANCELLED
    assert kwargs["payload"] == {
        "previous_event_id": 7,
        "reason_code": ReasonCode.OTHER_CANCELLED.value,
        "full_ru": "передумала",
        "full_uz": "fikrim o'zgardi",
        "original_lang": "ru",
        "normalized_by_llm": True,
    }
    assert kwargs["payload"]["reason_code"] == "other_cancelled"


async def test_cancel_other_preserves_uz_source(
    service: OtherService,
    writer: AsyncMock,
) -> None:
    """All bilingual fields propagate to payload regardless of source lang."""
    await service.cancel_other(
        contact_id=10,
        telegram_id=20,
        previous_event_id=99,
        original_lang="uz",
        normalized_by_llm=False,
        full_ru="заболела",
        full_uz="kasal bo'ldi",
    )
    payload = writer.append.await_args.kwargs["payload"]
    assert payload["full_ru"] == "заболела"
    assert payload["full_uz"] == "kasal bo'ldi"
    assert payload["original_lang"] == "uz"
    assert payload["normalized_by_llm"] is False


async def test_returned_event_id_matches_writer_value(
    writer: AsyncMock,
) -> None:
    """Each method returns the event_id from the writer's mock return value."""
    writer.append = AsyncMock(side_effect=[101, 102, 103, 104])
    service = OtherService(writer=writer)

    saved_id = await service.save_waiting_other(
        contact_id=1,
        telegram_id=1,
        original_lang="ru",
        normalized_by_llm=False,
        end_date=date(2026, 5, 1),
    )
    completed_id = await service.complete_other(
        contact_id=1,
        telegram_id=1,
        previous_event_id=101,
    )
    rescheduled_id = await service.reschedule_other(
        contact_id=1,
        telegram_id=1,
        previous_event_id=101,
        new_end_date=date(2026, 5, 5),
    )
    cancelled_id = await service.cancel_other(
        contact_id=1,
        telegram_id=1,
        previous_event_id=101,
        original_lang="ru",
        normalized_by_llm=False,
    )
    assert (saved_id, completed_id, rescheduled_id, cancelled_id) == (
        101,
        102,
        103,
        104,
    )
