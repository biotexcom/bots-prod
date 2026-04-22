"""Tests for PotentialTopicService."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import stamina
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramRetryAfter,
)
from fakeredis.aioredis import FakeRedis

from potential.errors import TopicCreationError
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.topic_service import PotentialTopicService


@pytest.fixture(autouse=True)
def _fast_stamina() -> object:
    """Keep retries on (attempts=3), but skip the waits so tests don't sleep."""
    # `testing=True, attempts=3` keeps actual retry count for assertions while zeroing wait.
    return stamina.set_testing(testing=True, attempts=3)


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
def topics_api() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def bot() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(
    bot: AsyncMock,
    session: RedisPotentialSession,
    topics_api: AsyncMock,
) -> PotentialTopicService:
    return PotentialTopicService(bot=bot, session=session, topics=topics_api)


async def test_ensure_topic_creates_when_redis_empty(
    service: PotentialTopicService,
    session: RedisPotentialSession,
    topics_api: AsyncMock,
    bot: AsyncMock,
) -> None:
    topics_api.create_topic.return_value = 1001
    thread_id = await service.ensure_potential_topic(42)
    assert thread_id == 1001
    topics_api.create_topic.assert_awaited_once_with(
        bot,
        chat_id=42,
        name="⭐ Потенциальные",
    )
    assert await session.get_thread_id(42) == 1001


async def test_ensure_topic_uses_uzbek_title_when_lang_is_uz(
    service: PotentialTopicService,
    topics_api: AsyncMock,
    bot: AsyncMock,
) -> None:
    from libs.i18n import _lang_var

    topics_api.create_topic.return_value = 1001
    token = _lang_var.set("uz")
    try:
        await service.ensure_potential_topic(42)
    finally:
        _lang_var.reset(token)

    topics_api.create_topic.assert_awaited_once_with(
        bot,
        chat_id=42,
        name="⭐ Potensial",
    )


async def test_ensure_topic_reuses_cached_thread_id(
    service: PotentialTopicService,
    session: RedisPotentialSession,
    topics_api: AsyncMock,
) -> None:
    await session.save_thread_id(42, 2222)
    thread_id = await service.ensure_potential_topic(42)
    assert thread_id == 2222
    topics_api.create_topic.assert_not_called()


async def test_ensure_topic_raises_after_retries(
    service: PotentialTopicService,
    topics_api: AsyncMock,
) -> None:
    topics_api.create_topic.side_effect = TelegramBadRequest(
        method=None,
        message="quota",  # type: ignore[arg-type]
    )
    with pytest.raises(TopicCreationError):
        await service.ensure_potential_topic(42)
    assert topics_api.create_topic.await_count == 3


async def test_ensure_topic_retries_on_flood_then_succeeds(
    service: PotentialTopicService,
    topics_api: AsyncMock,
) -> None:
    topics_api.create_topic.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),  # type: ignore[arg-type]
        1001,
    ]
    assert await service.ensure_potential_topic(42) == 1001
    assert topics_api.create_topic.await_count == 2


async def test_hide_if_empty_calls_bot(
    service: PotentialTopicService,
    session: RedisPotentialSession,
    topics_api: AsyncMock,
    bot: AsyncMock,
) -> None:
    await session.save_thread_id(42, 777)
    await session.save_msg_id(42, 100)
    await service.hide_potential_if_empty(42)
    topics_api.hide_topic.assert_awaited_once_with(
        bot,
        chat_id=42,
        thread_id=777,
    )
    assert await session.get_thread_id(42) == 777  # thread_id stays
    assert await session.get_msg_id(42) is None  # msg_id cleared


async def test_hide_if_empty_no_op_when_no_thread(
    service: PotentialTopicService,
    topics_api: AsyncMock,
) -> None:
    await service.hide_potential_if_empty(42)
    topics_api.hide_topic.assert_not_called()


async def test_hide_if_empty_swallows_expected_errors(
    service: PotentialTopicService,
    session: RedisPotentialSession,
    topics_api: AsyncMock,
) -> None:
    await session.save_thread_id(42, 777)
    topics_api.hide_topic.side_effect = TelegramBadRequest(
        method=None,
        message="no topic",  # type: ignore[arg-type]
    )
    # Must not raise
    await service.hide_potential_if_empty(42)


async def test_refresh_work_message_deletes_old(
    service: PotentialTopicService,
    session: RedisPotentialSession,
    bot: AsyncMock,
) -> None:
    await session.save_msg_id(42, 555)
    await service.refresh_potential_work_message(42)
    bot.delete_message.assert_awaited_once_with(chat_id=42, message_id=555)
    assert await session.get_msg_id(42) is None


async def test_refresh_work_message_noop_when_no_msg_id(
    service: PotentialTopicService,
    bot: AsyncMock,
) -> None:
    await service.refresh_potential_work_message(42)
    bot.delete_message.assert_not_called()


async def test_refresh_work_message_swallows_expected_errors(
    service: PotentialTopicService,
    session: RedisPotentialSession,
    bot: AsyncMock,
) -> None:
    await session.save_msg_id(42, 555)
    bot.delete_message.side_effect = TelegramNotFound(
        method=None,
        message="gone",  # type: ignore[arg-type]
    )
    await service.refresh_potential_work_message(42)
    assert await session.get_msg_id(42) is None


async def test_refresh_work_message_swallows_forbidden(
    service: PotentialTopicService,
    session: RedisPotentialSession,
    bot: AsyncMock,
) -> None:
    await session.save_msg_id(42, 555)
    bot.delete_message.side_effect = TelegramForbiddenError(
        method=None,
        message="blocked",  # type: ignore[arg-type]
    )
    await service.refresh_potential_work_message(42)
    assert await session.get_msg_id(42) is None
