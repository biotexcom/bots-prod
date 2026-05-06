"""DifService — Track D transactional write tests."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest

from potential.errors import DifEventAlreadyExists
from potential.models.enums import EventType
from potential.services.dif_service import DifService

# ---- helpers ----


class _AsyncCtx:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc_info: object) -> bool:
        return False


def _make_pool(conn: object) -> AsyncMock:
    pool = AsyncMock(spec=asyncpg.Pool)

    class _Acquire:
        async def __aenter__(self_inner) -> object:
            return conn

        async def __aexit__(self_inner, *exc_info: object) -> bool:
            return False

    pool.acquire = MagicMock(return_value=_Acquire())
    return pool


def _make_conn() -> MagicMock:
    conn = MagicMock(spec=asyncpg.Connection)
    conn.transaction = MagicMock(return_value=_AsyncCtx())
    return conn


# ---- fixtures ----


@pytest.fixture
def conn() -> MagicMock:
    return _make_conn()


@pytest.fixture
def pool(conn: MagicMock) -> AsyncMock:
    return _make_pool(conn)


@pytest.fixture
def events_repo() -> AsyncMock:
    mock = AsyncMock()
    mock.append.return_value = 100
    mock.append_on_conn.return_value = 100
    return mock


@pytest.fixture
def contacts() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(pool: AsyncMock, events_repo: AsyncMock, contacts: AsyncMock) -> DifService:
    return DifService(pool=pool, events=events_repo, contacts=contacts)


# --- mark_dif_skipped ---


async def test_mark_dif_skipped(service: DifService, events_repo: AsyncMock) -> None:
    eid = await service.mark_dif_skipped(
        contact_id=1,
        telegram_id=999,
        short_ru="передумала",
        short_uz="fikrdan qaytdi",
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="полная причина",
        full_uz="to'liq sabab",
    )
    assert eid == 100
    events_repo.append.assert_called_once()
    call_kw = events_repo.append.call_args.kwargs
    assert call_kw["event_type"] == EventType.DIF_SKIPPED
    assert call_kw["payload"]["short_ru"] == "передумала"
    assert call_kw["payload"]["full_ru"] == "полная причина"


async def test_mark_dif_skipped_fallback_full_to_short(
    service: DifService,
    events_repo: AsyncMock,
) -> None:
    await service.mark_dif_skipped(
        contact_id=1,
        telegram_id=999,
        short_ru="передумала",
        short_uz="fikrdan qaytdi",
        original_lang="ru",
        normalized_by_llm=True,
    )
    call_kw = events_repo.append.call_args.kwargs
    assert call_kw["payload"]["full_ru"] == "передумала"
    assert call_kw["payload"]["full_uz"] == "fikrdan qaytdi"


# --- reschedule_dif ---


async def test_reschedule_dif(service: DifService, events_repo: AsyncMock) -> None:
    eid = await service.reschedule_dif(
        contact_id=1,
        telegram_id=999,
        new_date=date(2026, 5, 15),
    )
    assert eid == 100
    call_kw = events_repo.append.call_args.kwargs
    assert call_kw["event_type"] == EventType.DIF_RESCHEDULED
    assert call_kw["payload"]["new_date"] == "2026-05-15"
    assert "short_ru" not in call_kw["payload"]


async def test_reschedule_dif_with_llm(
    service: DifService,
    events_repo: AsyncMock,
) -> None:
    eid = await service.reschedule_dif(
        contact_id=1,
        telegram_id=999,
        new_date=date(2026, 5, 15),
        short_ru="ждём",
        short_uz="kutamiz",
        full_ru="врач просил подождать",
        full_uz="shifokor kutishni so'radi",
    )
    assert eid == 100
    call_kw = events_repo.append.call_args.kwargs
    assert call_kw["payload"]["short_ru"] == "ждём"
    assert call_kw["payload"]["full_ru"] == "врач просил подождать"


# --- mark_not_flown ---


async def test_mark_not_flown(service: DifService, events_repo: AsyncMock) -> None:
    eid = await service.mark_not_flown(
        contact_id=1,
        telegram_id=999,
        short_ru="не улетела",
        short_uz="uchib ketmadi",
        original_lang="ru",
        normalized_by_llm=True,
        full_ru="проблемы с визой",
        full_uz="viza bilan muammo",
    )
    assert eid == 100
    call_kw = events_repo.append.call_args.kwargs
    assert call_kw["event_type"] == EventType.NOT_FLOWN
    assert call_kw["payload"]["full_ru"] == "проблемы с визой"
    assert call_kw["payload"]["full_uz"] == "viza bilan muammo"


async def test_mark_not_flown_fallback_full_to_short(
    service: DifService,
    events_repo: AsyncMock,
) -> None:
    await service.mark_not_flown(
        contact_id=1,
        telegram_id=999,
        short_ru="не улетела",
        short_uz="uchib ketmadi",
        original_lang="ru",
        normalized_by_llm=True,
    )
    call_kw = events_repo.append.call_args.kwargs
    assert call_kw["payload"]["full_ru"] == "не улетела"
    assert call_kw["payload"]["full_uz"] == "uchib ketmadi"


# --- reschedule_flight ---


async def test_reschedule_flight(service: DifService, events_repo: AsyncMock) -> None:
    eid = await service.reschedule_flight(
        contact_id=1,
        telegram_id=999,
        new_date=date(2026, 5, 25),
    )
    assert eid == 100
    call_kw = events_repo.append.call_args.kwargs
    assert call_kw["event_type"] == EventType.FLIGHT_RESCHEDULED
    assert call_kw["payload"]["new_date"] == "2026-05-25"
    assert "short_ru" not in call_kw["payload"]


# --- mark_dif_injected (transactional) ---


async def test_mark_dif_injected_without_coke(
    service: DifService,
    events_repo: AsyncMock,
) -> None:
    events_repo.append_on_conn.return_value = 200
    eid = await service.mark_dif_injected(
        contact_id=1,
        telegram_id=999,
        dif_date=date(2026, 5, 6),
        previous_coke_event_id=None,
    )
    assert eid == 200
    assert events_repo.append_on_conn.call_count == 1
    call_kw = events_repo.append_on_conn.call_args.kwargs
    assert call_kw["event_type"] == EventType.DIF_INJECTED


async def test_mark_dif_injected_with_coke_auto_stop(
    service: DifService,
    events_repo: AsyncMock,
) -> None:
    events_repo.append_on_conn.side_effect = [200, 201]
    eid = await service.mark_dif_injected(
        contact_id=1,
        telegram_id=999,
        dif_date=date(2026, 5, 6),
        previous_coke_event_id=50,
    )
    assert eid == 200
    assert events_repo.append_on_conn.call_count == 2
    coke_call_kw = events_repo.append_on_conn.call_args_list[1].kwargs
    assert coke_call_kw["event_type"] == EventType.ACTION_CANCELLED
    assert coke_call_kw["payload"]["reason_code"] == "stopped_coke"


async def test_mark_dif_injected_unique_violation(
    service: DifService,
    events_repo: AsyncMock,
) -> None:
    events_repo.append_on_conn.side_effect = asyncpg.UniqueViolationError(
        "duplicate",
    )
    with pytest.raises(DifEventAlreadyExists):
        await service.mark_dif_injected(
            contact_id=1,
            telegram_id=999,
            dif_date=date(2026, 5, 6),
            previous_coke_event_id=None,
        )


# --- mark_flown (transactional) ---


async def test_mark_flown_without_coke(
    service: DifService,
    events_repo: AsyncMock,
    contacts: AsyncMock,
    conn: MagicMock,
) -> None:
    events_repo.append_on_conn.return_value = 300
    eid = await service.mark_flown(
        contact_id=1,
        telegram_id=999,
        flight_date=date(2026, 5, 20),
        previous_coke_event_id=None,
    )
    assert eid == 300
    assert events_repo.append_on_conn.call_count == 1
    contacts.mark_in_program_on_conn.assert_called_once_with(conn, 1)


async def test_mark_flown_with_coke_auto_stop(
    service: DifService,
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> None:
    events_repo.append_on_conn.side_effect = [300, 301]
    eid = await service.mark_flown(
        contact_id=1,
        telegram_id=999,
        flight_date=date(2026, 5, 20),
        previous_coke_event_id=50,
    )
    assert eid == 300
    assert events_repo.append_on_conn.call_count == 2
    contacts.mark_in_program_on_conn.assert_called_once()


async def test_mark_flown_unique_violation(
    service: DifService,
    events_repo: AsyncMock,
    contacts: AsyncMock,
) -> None:
    events_repo.append_on_conn.side_effect = asyncpg.UniqueViolationError(
        "duplicate",
    )
    with pytest.raises(DifEventAlreadyExists):
        await service.mark_flown(
            contact_id=1,
            telegram_id=999,
            flight_date=date(2026, 5, 20),
            previous_coke_event_id=None,
        )
