"""PotCard handlers -- BACK_TO_LIST wires list render, all others pop dev-alert."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
)
from apps.potential.features.potential_pipeline.handlers.card import (
    create_card_router,
    handle_pot_card_action,
    handle_pot_card_back_to_list,
)
from apps.potential.features.potential_pipeline.render.list_view import (
    drain_pending_list_renders,
)
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
async def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
async def session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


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


async def test_return_to_queue_no_session_contact_id_pops_session_expired(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    from apps.potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_card_action(
        _mk_cq(CardAction.RETURN_TO_QUEUE, fake_bot),
        PotCard(action=CardAction.RETURN_TO_QUEUE),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
    )
    assert ca.text == MainCardTemplates.popup_session_expired()


async def test_archive_action_with_no_session_contact_id_pops_session_expired(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    from apps.potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None
    await handle_pot_card_action(
        _mk_cq(CardAction.ARCHIVE, fake_bot),
        PotCard(action=CardAction.ARCHIVE),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=AsyncMock(),
    )
    assert ca.text == MainCardTemplates.popup_session_expired()


@pytest.mark.parametrize(
    "action",
    [
        CardAction.PERIOD,
        CardAction.ANALYSES,
        CardAction.OTHER,
    ],
)
async def test_mode_guard_blocks_doctor_rejected_track_actions(
    action: CardAction,
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    from apps.potential.models.enums import TrackStateKind
    from apps.potential.models.track_state import (
        CokeState,
        OtherTrackState,
        PeriodState,
    )

    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    card = AsyncMock()
    card.mode = CardMode.REJECTED
    card.period = PeriodState()
    card.coke = CokeState()
    card.track_c = OtherTrackState(kind=TrackStateKind.EMPTY)
    card.doctor_1st = Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=42)

    await handle_pot_card_action(
        _mk_cq(action, fake_bot),
        PotCard(action=action),
        ca,
        fsm,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=card_fetcher,
    )
    from apps.potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )

    assert ca.text is not None
    # fix-5 (owner ruling 2026-07-27): a reject with NO recorded words wears the
    # authored full-stop line; the doctor's own words appear when he left any.
    assert ca.text == MainCardTemplates.popup_door_full_stop()


async def test_back_to_list_renders_list(
    redis: FakeRedis,
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    await redis.hset("call:session:1", "main_msg_id", "123")  # type: ignore[misc]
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
        pipeline_added_at=datetime(2026, 4, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, -1),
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

    await handle_pot_card_back_to_list(
        _mk_cq(CardAction.BACK_TO_LIST, fake_bot),
        fsm,
        session=session,
        list_fetcher=list_fetcher,
        main_msg=AsyncMock(),
    )
    list_fetcher.fetch_page.assert_awaited_once_with(
        1,
        filter_=None,
        page=2,
        search_query=None,
        sub_filter=None,
    )
    await drain_pending_list_renders()


async def test_back_to_list_no_msg_id_returns_early(
    session: RedisPotentialSession,
    fsm: FSMContext,
) -> None:
    await session.save_ui_state(
        1,
        page=2,
        filter_key=None,
        opened_contact_id=42,
    )
    fake_bot = AsyncMock()
    list_fetcher = AsyncMock()

    await handle_pot_card_back_to_list(
        _mk_cq(CardAction.BACK_TO_LIST, fake_bot),
        fsm,
        session=session,
        list_fetcher=list_fetcher,
        main_msg=AsyncMock(),
    )
    assert await fsm.get_state() is None
    list_fetcher.fetch_page.assert_not_awaited()


def test_card_router_narrow_handlers_before_generic() -> None:
    """Narrow card action handlers must precede the generic PotCard handler."""
    router = create_card_router()
    handlers = router.callback_query.handlers
    assert len(handlers) >= 3
    names = [h.callback.__name__ for h in handlers]
    generic_idx = names.index("on_card_action")
    assert names.index("on_transfer_screen") < generic_idx
    assert names.index("on_back_to_list") < generic_idx
