"""Tests for CallTopicService."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
import stamina
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.call_topic_service import CallTopicService
from potential.errors import TopicCreationError


@pytest.fixture(autouse=True)
def _fast_stamina() -> object:
    return stamina.set_testing(testing=True, attempts=3)


@pytest.fixture
async def session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


@pytest.fixture
def topics_api() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def bot() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(
    bot: AsyncMock,
    session: RedisTraineeSession,
    topics_api: AsyncMock,
) -> CallTopicService:
    return CallTopicService(
        bot=bot, trainee_session=session, topics=topics_api,
    )


async def test_ensure_call_topic_reuses_cached(
    service: CallTopicService,
    session: RedisTraineeSession,
    topics_api: AsyncMock,
) -> None:
    await session.save_call_topic_thread_id(123, 42)
    assert await service.ensure_call_topic(123) == 42
    topics_api.create_topic.assert_not_called()


async def test_ensure_call_topic_creates_and_saves(
    service: CallTopicService,
    session: RedisTraineeSession,
    topics_api: AsyncMock,
    bot: AsyncMock,
) -> None:
    topics_api.create_topic.return_value = 555
    assert await service.ensure_call_topic(123) == 555
    topics_api.create_topic.assert_awaited_once_with(
        bot, chat_id=123, name="📞 Обзвон",
    )
    assert await session.get_call_topic_thread_id(123) == 555


async def test_ensure_call_topic_uses_uzbek_title_when_lang_is_uz(
    service: CallTopicService,
    topics_api: AsyncMock,
    bot: AsyncMock,
) -> None:
    from libs.i18n import _lang_var

    topics_api.create_topic.return_value = 555
    token = _lang_var.set("uz")
    try:
        await service.ensure_call_topic(123)
    finally:
        _lang_var.reset(token)

    topics_api.create_topic.assert_awaited_once_with(
        bot, chat_id=123, name="📞 Qo'ng'iroqlar",
    )


async def test_ensure_call_topic_retries_then_raises(
    service: CallTopicService,
    topics_api: AsyncMock,
) -> None:
    topics_api.create_topic.side_effect = TelegramBadRequest(
        method=None, message="quota",  # type: ignore[arg-type]
    )
    with pytest.raises(TopicCreationError):
        await service.ensure_call_topic(123)
    assert topics_api.create_topic.await_count == 3


async def test_ensure_call_topic_retries_flood_then_succeeds(
    service: CallTopicService,
    topics_api: AsyncMock,
) -> None:
    topics_api.create_topic.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),  # type: ignore[arg-type]
        999,
    ]
    assert await service.ensure_call_topic(123) == 999
    assert topics_api.create_topic.await_count == 2
