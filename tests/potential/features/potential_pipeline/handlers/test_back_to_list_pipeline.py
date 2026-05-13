"""BACK_TO_LIST must use get_handler_state (pipeline) for msg_id + UI state."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, Chat, Message, User
from aiogram.utils.callback_answer import CallbackAnswer
from fakeredis.aioredis import FakeRedis

from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


def _mk_cq(bot: AsyncMock) -> CallbackQuery:
    msg = Message.model_construct(
        message_id=555,
        date=0,
        chat=Chat(id=99, type="private"),
    )
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=99, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotCard(action=CardAction.BACK_TO_LIST).pack(),
        message=msg,
    )
    cq._bot = bot
    return cq


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test"
    return s


async def test_back_to_list_uses_pipeline() -> None:
    redis = FakeRedis(decode_responses=True)
    session = RedisPotentialSession(redis)
    await session.save_ui_state(99, page=1, filter_key=None, opened_contact_id=42)

    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99)
    fsm = FSMContext(storage=storage, key=key)

    bot = AsyncMock()
    cb = _mk_cq(bot)
    callback_answer = CallbackAnswer(answered=False)

    list_fetcher = AsyncMock()
    page_data = MagicMock(page=1)
    list_fetcher.fetch_page.return_value = page_data

    mock_handler_state = AsyncMock(
        return_value=(
            555,
            {
                "page": 1,
                "filter": None,
                "opened_contact_id": 42,
                "search_query": None,
                "sub_filter": None,
            },
        ),
    )

    with patch.object(RedisPotentialSession, "get_handler_state", mock_handler_state):
        await handle_pot_card_action(
            cb,
            PotCard(action=CardAction.BACK_TO_LIST),
            callback_answer,
            fsm,
            session=session,
            list_fetcher=list_fetcher,
            card_fetcher=AsyncMock(),
            program_type_setter=AsyncMock(),
            settings=_settings(),
        )

    mock_handler_state.assert_awaited_once_with(99)
    list_fetcher.fetch_page.assert_awaited_once()
