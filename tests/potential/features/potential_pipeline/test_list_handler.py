"""Handlers: list page + open card -- direct invocation of module-level helpers."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from call_bot.models.contact import Contact
from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    PotListOpen,
    PotListPage,
)
from potential.features.potential_pipeline.handlers.list import (
    handle_pot_list_open,
    handle_pot_list_page,
)
from potential.features.potential_pipeline.render.list_view import (
    drain_pending_list_renders,
)
from potential.features.potential_pipeline.render.main_card import (
    drain_pending_card_renders,
)
from potential.features.potential_pipeline.states import CardSG
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


def _empty_page(page: int = 1) -> ListPageData:
    return ListPageData(
        rows=(),
        page=page,
        total_pages=0,
        total=0,
        filter=None,
        counts={},
    )


def _page_with_one(contact_id: int = 42) -> ListPageData:
    row = CandidateRow(
        id=contact_id,
        name="Маша",
        pipeline_added_at=datetime(2026, 4, 1),
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, -contact_id),
    )
    return ListPageData(
        rows=(row,),
        page=1,
        total_pages=1,
        total=1,
        filter=None,
        counts={},
    )


def _mk_card(contact_id: int = 42) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=contact_id,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def trainee_session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


@pytest.fixture
def fake_bot() -> AsyncMock:
    m = AsyncMock()
    m.edit_message_text.return_value = None
    return m


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


def _mk_cq(
    *,
    callback_data: str,
    telegram_id: int,
    bot: AsyncMock,
) -> CallbackQuery:
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=telegram_id, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=callback_data,
    )
    cq._bot = bot  # type: ignore[attr-defined]
    return cq


async def test_pot_list_page_dead_end_sentinel_pops_alert(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
):
    """Phase S11: page<=0 → dead-end popup, no fetch."""
    await trainee_session.save_main_msg_id(1, 123)
    list_fetcher = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    await handle_pot_list_page(
        _mk_cq(
            callback_data=PotListPage(page=0).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListPage(page=0),
        ca,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
    )

    list_fetcher.fetch_page.assert_not_awaited()
    assert ca.text is not None


async def test_pot_list_page_happy_path_fires_render(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
):
    await trainee_session.save_main_msg_id(1, 123)
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = _page_with_one()

    await handle_pot_list_page(
        _mk_cq(
            callback_data=PotListPage(page=1).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListPage(page=1),
        AsyncMock(),
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
    )
    await drain_pending_list_renders()
    fake_bot.edit_message_text.assert_awaited()


async def test_pot_list_page_no_msg_id_returns_early(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
):
    # No save_main_msg_id call -> None.
    list_fetcher = AsyncMock()
    await handle_pot_list_page(
        _mk_cq(
            callback_data=PotListPage(page=1).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListPage(page=1),
        AsyncMock(),
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
    )
    list_fetcher.fetch_page.assert_not_awaited()


async def test_pot_list_open_stores_contact_id_in_fsm(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
    fsm: FSMContext,
):
    await trainee_session.save_main_msg_id(1, 123)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _mk_card(contact_id=42)

    ca = AsyncMock()
    ca.text = None

    await handle_pot_list_open(
        _mk_cq(
            callback_data=PotListOpen(contact_id=42).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListOpen(contact_id=42),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
    )
    await drain_pending_card_renders()

    assert await fsm.get_state() == CardSG.viewing.state
    data = await fsm.get_data()
    assert data["contact_id"] == 42


async def test_pot_list_open_no_msg_id_returns_early(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
    fsm: FSMContext,
):
    # No save_main_msg_id -> None.
    card_fetcher = AsyncMock()

    await handle_pot_list_open(
        _mk_cq(
            callback_data=PotListOpen(contact_id=42).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListOpen(contact_id=42),
        AsyncMock(),
        fsm,
        session=session,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
    )
    card_fetcher.fetch_card.assert_not_awaited()
    assert await fsm.get_state() is None


async def test_pot_list_open_contact_not_found_shows_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fake_bot: AsyncMock,
    fsm: FSMContext,
):
    from call_bot.errors import ContactNotFoundError

    await trainee_session.save_main_msg_id(1, 123)
    card_fetcher = AsyncMock()

    async def raise_missing(*_a, **_kw) -> None:
        raise ExceptionGroup("miss", [ContactNotFoundError(contact_id=42)])

    card_fetcher.fetch_card.side_effect = raise_missing

    ca = AsyncMock()
    ca.text = None

    await handle_pot_list_open(
        _mk_cq(
            callback_data=PotListOpen(contact_id=42).pack(),
            telegram_id=1,
            bot=fake_bot,
        ),
        PotListOpen(contact_id=42),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        card_fetcher=card_fetcher,
    )

    assert ca.text is not None
    assert "не найдена" in ca.text or "topilmadi" in ca.text
    fake_bot.edit_message_text.assert_not_awaited()
