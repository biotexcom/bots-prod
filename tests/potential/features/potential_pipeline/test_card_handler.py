"""PotCard handlers -- BACK_TO_LIST wires list render, all others pop dev-alert."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    FilterCategory,
    PotCard,
    PotFilter,
)
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
    handle_pot_filter_stub,
)
from potential.features.potential_pipeline.render.list_view import (
    drain_pending_list_renders,
)
from potential.models.enums import CardMode, TrackStateKind
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def trainee_session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


def _mk_cq(action: CardAction, bot: AsyncMock) -> CallbackQuery:
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=1, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotCard(action=action).pack(),
    )
    cq._bot = bot
    return cq


@pytest.mark.parametrize(
    "action",
    [
        CardAction.OTHER,
        CardAction.FINAL,
        CardAction.RETURN_TO_QUEUE,
    ],
)
async def test_disabled_card_action_shows_dev_popup(
    action: CardAction,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    # Mode-guard reads card.mode -- provide a NORMAL-mode card so the guard
    # does not pre-empt the disabled-action popup.
    card = AsyncMock()
    card.mode = CardMode.NORMAL
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    await fsm.update_data(contact_id=42)

    await handle_pot_card_action(
        _mk_cq(action, fake_bot),
        PotCard(action=action),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
    )
    assert ca.text is not None
    assert "разработке" in ca.text or "ishlanmoqda" in ca.text


async def test_archive_action_shows_coming_soon_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    # ARCHIVE is NOT in _TRACK_ACTIONS so mode guard skips it; the inline
    # branch always pops "Архив скоро".
    await handle_pot_card_action(
        _mk_cq(CardAction.ARCHIVE, fake_bot),
        PotCard(action=CardAction.ARCHIVE),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
    )
    assert ca.text is not None
    assert "Архив" in ca.text or "Arxiv" in ca.text


async def test_history_action_shows_coming_soon_popup(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_card_action(
        _mk_cq(CardAction.HISTORY, fake_bot),
        PotCard(action=CardAction.HISTORY),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
    )
    assert ca.text is not None
    assert "История" in ca.text or "Tarix" in ca.text


@pytest.mark.parametrize(
    ("mode", "action", "marker"),
    [
        (CardMode.REJECTED, CardAction.PERIOD, "не подходит"),
        (CardMode.REJECTED, CardAction.ANALYSES, "не подходит"),
        (CardMode.REJECTED, CardAction.OTHER, "не подходит"),
        (CardMode.REJECTED, CardAction.FINAL, "не подходит"),
        (CardMode.IN_PROGRAM, CardAction.PERIOD, "программе"),
        (CardMode.IN_PROGRAM, CardAction.ANALYSES, "программе"),
        (CardMode.NOT_JOINED, CardAction.PERIOD, "не попала"),
        (CardMode.NOT_JOINED, CardAction.ANALYSES, "не попала"),
    ],
)
async def test_mode_guard_blocks_track_actions_with_popup(
    mode: CardMode,
    action: CardAction,
    marker: str,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """PM-S5-9: cached-keyboard click after card moved to final mode."""
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    card = AsyncMock()
    card.mode = mode
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    await fsm.update_data(contact_id=42)

    await handle_pot_card_action(
        _mk_cq(action, fake_bot),
        PotCard(action=action),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
    )
    assert ca.text is not None
    assert marker in ca.text


async def test_back_to_list_renders_list(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    await trainee_session.save_main_msg_id(1, 123)
    await session.save_ui_state(
        1,
        page=2,
        filter_key=None,
        opened_contact_id=42,
    )
    fake_bot = AsyncMock()

    empty_row = CandidateRow(
        id=1,
        name="x",
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
    )
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = ListPageData(
        rows=(empty_row,),
        page=2,
        total_pages=3,
        total=25,
        filter=None,
        counts={},
    )

    await handle_pot_card_action(
        _mk_cq(CardAction.BACK_TO_LIST, fake_bot),
        PotCard(action=CardAction.BACK_TO_LIST),
        AsyncMock(),
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
        card_fetcher=AsyncMock(),
    )
    list_fetcher.fetch_page.assert_awaited_once_with(
        1,
        filter_=None,
        page=2,
    )
    await drain_pending_list_renders()


async def test_back_to_list_no_msg_id_returns_early(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    # Seed UI state with page but NO msg_id.
    await session.save_ui_state(
        1,
        page=2,
        filter_key=None,
        opened_contact_id=42,
    )
    fake_bot = AsyncMock()
    list_fetcher = AsyncMock()

    await handle_pot_card_action(
        _mk_cq(CardAction.BACK_TO_LIST, fake_bot),
        PotCard(action=CardAction.BACK_TO_LIST),
        AsyncMock(),
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=list_fetcher,
        card_fetcher=AsyncMock(),
    )
    assert await fsm.get_state() is None
    list_fetcher.fetch_page.assert_not_awaited()


async def test_filter_stub_pops_dev_popup() -> None:
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=1, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotFilter(category=FilterCategory.TODAY).pack(),
    )
    ca = AsyncMock()
    ca.text = None

    await handle_pot_filter_stub(
        cq,
        PotFilter(category=FilterCategory.TODAY),
        ca,
    )
    assert "разработке" in ca.text or "ishlanmoqda" in ca.text
