"""PotCard handlers -- BACK_TO_LIST wires list render, all others pop dev-alert."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
)
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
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


async def test_return_to_queue_no_fsm_contact_id_warns_and_returns(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S6 Phase 9: RETURN_TO_QUEUE removed from _DISABLED_ACTIONS.

    Missing `contact_id` -> handler logs a warning and returns silently
    (mirrors the ARCHIVE branch). The happy path lives in
    `tests/potential/features/potential_pipeline/handlers/callback/`.
    """
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    # No `contact_id` in FSM -> warning + early return.
    await handle_pot_card_action(
        _mk_cq(CardAction.RETURN_TO_QUEUE, fake_bot),
        PotCard(action=CardAction.RETURN_TO_QUEUE),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    # No popup, no edit.
    assert ca.text is None


async def test_archive_action_with_no_fsm_contact_id_warns_and_returns(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S6 Phase 8: ARCHIVE no longer surfaces a 'coming soon' popup.

    When `contact_id` is absent from FSM the handler logs a warning and
    returns without invoking enter_archive_flow / setting popup text. The
    happy path (with FSM contact_id) is covered in
    `tests/potential/features/potential_pipeline/handlers/archive/`.
    """
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    # No `contact_id` in FSM -> warning + early return.
    await handle_pot_card_action(
        _mk_cq(CardAction.ARCHIVE, fake_bot),
        PotCard(action=CardAction.ARCHIVE),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    # No popup, no edit.
    assert ca.text is None


async def test_history_action_with_no_main_msg_id_returns_silently(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    fsm: FSMContext,
) -> None:
    """S7: HISTORY now wires the real handler. With no main_msg_id in the
    trainee session, handle_pot_history_open logs a warning and returns
    silently (no popup, no edit). Happy path is covered by test_history_handler.
    """
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    history_fetcher = AsyncMock()
    await handle_pot_card_action(
        _mk_cq(CardAction.HISTORY, fake_bot),
        PotCard(action=CardAction.HISTORY),
        ca,
        fsm,
        session=session,
        trainee_session=trainee_session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
        history_fetcher=history_fetcher,
        settings=MagicMock(),
    )
    # No popup; history_fetcher.fetch_history was NOT called (early return on
    # missing main_msg_id).
    assert ca.text is None
    history_fetcher.fetch_history.assert_not_awaited()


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
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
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
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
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
        history_fetcher=AsyncMock(),
        settings=MagicMock(),
    )
    assert await fsm.get_state() is None
    list_fetcher.fetch_page.assert_not_awaited()


# S7: handle_pot_filter_stub removed -- filter menu is now wired via
# create_filter_menu_router (Task 7). See test_filter_menu_handlers.py for
# coverage of the open-menu / pick / reset / back-to-list handlers.
