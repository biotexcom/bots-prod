"""Tests for provide_menu crash resilience — bot must not crash when topic is unreachable."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Dispatcher, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup
from dishka import Provider, Scope, make_async_container, provide
from redis.asyncio import Redis

from libs.common.provide_menu import register_menu_hooks


class _FakeRedisProvider(Provider):
    def __init__(self, redis: AsyncMock) -> None:
        super().__init__()
        self._redis = redis

    @provide(scope=Scope.APP)
    def get_redis(self) -> Redis:
        return self._redis  # type: ignore[return-value]


def _make_fake_redis(get_returns: str | None = None) -> AsyncMock:
    fake = AsyncMock()
    fake.get = AsyncMock(return_value=get_returns)
    fake.set = AsyncMock()
    fake.delete = AsyncMock()
    return fake


def _menu_kwargs() -> dict[str, object]:
    return {
        "group_id": -100123,
        "thread_id": 7,
        "header": "Hello",
        "keyboard": InlineKeyboardMarkup(inline_keyboard=[]),
        "log_prefix": "test_resilience",
    }


def _make_dp_with_redis(
    router: Router, fake_redis: AsyncMock,
) -> tuple[Dispatcher, object]:
    container = make_async_container(_FakeRedisProvider(fake_redis))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    dp["dishka_container"] = container
    return dp, container


class TestStartupCrashResilience:
    async def test_startup_does_not_crash_when_send_message_raises_bad_request(
        self,
    ) -> None:
        """Bot must not crash when the topic is unreachable (e.g. thread deleted)."""
        router = Router(name="test_resilience_bad_request")
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]

        fake_redis = _make_fake_redis(get_returns=None)
        dp, container = _make_dp_with_redis(router, fake_redis)
        bot = AsyncMock()
        bot.send_message.side_effect = TelegramBadRequest(
            method=MagicMock(),
            message="Bad Request: message thread not found",
        )

        # Must not raise — exception is swallowed with logger.exception
        await dp.emit_startup(bot=bot, dispatcher=dp)

        bot.send_message.assert_awaited_once()
        # Redis.set must NOT be called since send_message failed
        fake_redis.set.assert_not_awaited()
        await container.close()  # type: ignore[union-attr]

    async def test_startup_does_not_crash_when_redis_get_raises(self) -> None:
        """Bot must not crash when Redis is temporarily unavailable on startup."""
        router = Router(name="test_resilience_redis_error")
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]

        fake_redis = _make_fake_redis()
        fake_redis.get.side_effect = ConnectionError("Redis connection refused")
        dp, container = _make_dp_with_redis(router, fake_redis)
        bot = AsyncMock()

        # Must not raise
        await dp.emit_startup(bot=bot, dispatcher=dp)

        bot.send_message.assert_not_awaited()
        await container.close()  # type: ignore[union-attr]

    async def test_startup_continues_normally_after_resilience_path(self) -> None:
        """Normal startup still works correctly (regression check)."""
        router = Router(name="test_resilience_normal")
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]

        fake_redis = _make_fake_redis(get_returns=None)
        dp, container = _make_dp_with_redis(router, fake_redis)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=77)

        await dp.emit_startup(bot=bot, dispatcher=dp)

        bot.send_message.assert_awaited_once()
        fake_redis.set.assert_awaited_once_with("menu:test_resilience", "77")
        await container.close()  # type: ignore[union-attr]
