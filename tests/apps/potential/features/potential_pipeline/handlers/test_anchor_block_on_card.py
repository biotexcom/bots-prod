"""S48 Fix 6: anchor shows danger on card open, clears on back-to-list."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fakeredis.aioredis import FakeRedis

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.potential.features.potential_pipeline.callbacks import PotListOpen
from apps.potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_back_to_list,
)
from apps.potential.features.potential_pipeline.handlers.list import (
    handle_pot_list_open,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


@pytest.fixture
def trainee_session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


def _cb(tid: int = 42) -> MagicMock:
    user = MagicMock(id=tid)
    cb = MagicMock(from_user=user)
    cb.bot = MagicMock()
    cb.bot.edit_message_text = AsyncMock()
    cb.bot.edit_message_reply_markup = AsyncMock()
    return cb


async def test_card_open_sets_anchor_block(
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    redis: FakeRedis,
) -> None:
    tid = 42
    await trainee_session.save_main_msg_id(tid, 999)
    main_msg = AsyncMock(spec=MainMessageService)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = MagicMock(spec=PotentialCardData)
    settings = MagicMock()
    settings.call.webapp_url = ""

    with patch(
        "apps.potential.features.potential_pipeline.handlers.list.fire_and_forget_card_render"
    ):
        await handle_pot_list_open(
            _cb(tid),
            PotListOpen(contact_id=100),
            AsyncMock(),
            AsyncMock(),
            session=session,
            trainee_session=trainee_session,
            card_fetcher=card_fetcher,
            settings=settings,
            main_msg=main_msg,
        )

    main_msg.set_anchor_block.assert_awaited_once_with(
        tid, blocked_tabs=frozenset({"obzvon", "qa"})
    )


async def test_back_to_list_clears_anchor_block(
    session: RedisPotentialSession,
    redis: FakeRedis,
) -> None:
    tid = 42
    await redis.hset(f"call:session:{tid}", "main_msg_id", "999")  # type: ignore[misc]
    await session.save_ui_state(tid, page=1, filter_key=None, opened_contact_id=100)
    main_msg = AsyncMock(spec=MainMessageService)
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = MagicMock(
        rows=(),
        page=1,
        filter=None,
        counts={},
    )
    state = AsyncMock()

    await handle_pot_card_back_to_list(
        _cb(tid),
        state,
        session=session,
        list_fetcher=list_fetcher,
        main_msg=main_msg,
    )

    main_msg.set_anchor_block.assert_awaited_once_with(tid, blocked_tabs=frozenset())
    state.clear.assert_awaited_once()
