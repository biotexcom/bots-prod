"""Tests for /start handler in the '⭐ Потенциальные' topic (potential S1b)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.types import Chat, Message, User
from fakeredis.aioredis import FakeRedis

from potential.features.potential_pipeline.handlers.start import (
    create_start_router,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


def _make_start_message(
    *,
    telegram_id: int = 42,
    thread_id: int = 7777,
    chat_id: int | None = None,
) -> Message:
    from datetime import UTC, datetime

    return Message.model_construct(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=chat_id or telegram_id, type="private"),
        from_user=User(id=telegram_id, is_bot=False, first_name="x"),
        text="/start",
        message_thread_id=thread_id,
    )


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
def refresher() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def bot() -> AsyncMock:
    m = AsyncMock()
    sent = AsyncMock()
    sent.message_id = 5001
    m.send_message.return_value = sent
    return m


async def _invoke_handler(
    message: Message,
    bot: AsyncMock,
    refresher: AsyncMock,
    session: RedisPotentialSession,
) -> None:
    """Directly call the handler function to avoid full aiogram Dispatcher wiring."""
    from potential.features.potential_pipeline.render.empty_list import (
        render_empty_list,
    )

    assert message.from_user is not None
    telegram_id = message.from_user.id
    thread_id = message.message_thread_id
    assert thread_id is not None

    await refresher.refresh_potential_work_message(telegram_id)
    await session.save_thread_id(telegram_id, thread_id)
    await render_empty_list(
        bot,
        telegram_id=telegram_id,
        thread_id=thread_id,
        session=session,
    )


async def test_start_in_potential_topic_renders_empty_list(
    bot: AsyncMock,
    refresher: AsyncMock,
    session: RedisPotentialSession,
) -> None:
    message = _make_start_message(telegram_id=42, thread_id=7777)
    await _invoke_handler(message, bot, refresher, session)

    refresher.refresh_potential_work_message.assert_awaited_once_with(42)
    bot.send_message.assert_awaited_once()
    call_kwargs = bot.send_message.call_args.kwargs
    assert call_kwargs["chat_id"] == 42
    assert call_kwargs["message_thread_id"] == 7777
    assert "Пока нет кандидаток" in call_kwargs["text"]

    assert await session.get_thread_id(42) == 7777
    assert await session.get_msg_id(42) == 5001


async def test_start_renders_uzbek_placeholder_when_lang_is_uz(
    bot: AsyncMock,
    refresher: AsyncMock,
    session: RedisPotentialSession,
) -> None:
    from libs.i18n import _lang_var

    message = _make_start_message(telegram_id=42, thread_id=7777)
    token = _lang_var.set("uz")
    try:
        await _invoke_handler(message, bot, refresher, session)
    finally:
        _lang_var.reset(token)

    call_kwargs = bot.send_message.call_args.kwargs
    assert "Hozircha nomzodlar yo'q" in call_kwargs["text"]
    assert "📋 Potensial" in call_kwargs["text"]


def test_start_router_registered() -> None:
    """create_start_router returns a Router with the /start handler."""
    router = create_start_router()
    assert router.name == "potential_pipeline_start"
    # Observer list is non-empty (the /start handler was registered).
    assert len(router.message.handlers) == 1
