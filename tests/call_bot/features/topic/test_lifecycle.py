"""Tests for topic feature startup/shutdown lifecycle."""

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from redis.asyncio import Redis

_REGISTER_MENU_HOOKS = "call_bot.features.topic.register_menu_hooks"


class _FakeRedisProvider(Provider):
    def __init__(self, redis: AsyncMock) -> None:
        super().__init__()
        self._redis = redis

    @provide(scope=Scope.APP)
    def get_redis(self) -> Redis:
        return self._redis  # type: ignore[return-value]


def _make_fake_redis(get_returns: list[str | None] | str | None = None) -> AsyncMock:
    fake = AsyncMock()
    fake.get = AsyncMock()
    fake.set = AsyncMock()
    fake.delete = AsyncMock()
    if isinstance(get_returns, list):
        fake.get.side_effect = get_returns
    else:
        fake.get.return_value = get_returns
    return fake


def _make_dp_with_redis(
    fake_redis: AsyncMock | None = None,
) -> tuple[Dispatcher, AsyncMock, object]:
    if fake_redis is None:
        fake_redis = _make_fake_redis()
    container = make_async_container(_FakeRedisProvider(fake_redis))
    dp = Dispatcher(storage=MemoryStorage())
    dp["dishka_container"] = container
    return dp, fake_redis, container


class TestTopicStartup:
    async def test_calls_register_menu_hooks(self) -> None:
        with patch(_REGISTER_MENU_HOOKS) as mock_hooks:
            from call_bot.features.topic import setup

            setup()
            mock_hooks.assert_called_once()
            kwargs = mock_hooks.call_args.kwargs
            assert kwargs["log_prefix"] == "call"

    async def test_startup_calls_provide_menu(self) -> None:
        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=42,
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp, _, container = _make_dp_with_redis()
            dp.include_router(router)
            await dp.emit_startup(bot=AsyncMock(), dispatcher=dp)
            await container.close()  # type: ignore[union-attr]


class TestTopicShutdown:
    async def test_deletes_menu_message_with_correct_args(self) -> None:
        from libs.config import get_settings

        settings = get_settings()
        fake_redis = _make_fake_redis(get_returns=[None, "42"])

        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=42,
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp, _, container = _make_dp_with_redis(fake_redis)
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot, dispatcher=dp)
            await dp.emit_shutdown(bot=bot, dispatcher=dp)
            bot.delete_message.assert_awaited_once_with(
                settings.call.topic_group_id,
                42,
            )
            await container.close()  # type: ignore[union-attr]

    async def test_shutdown_suppresses_telegram_error(self) -> None:
        from aiogram.exceptions import TelegramAPIError

        fake_redis = _make_fake_redis(get_returns=[None, "42"])

        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=42,
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp, _, container = _make_dp_with_redis(fake_redis)
            dp.include_router(router)
            bot = AsyncMock()
            bot.delete_message.side_effect = TelegramAPIError(
                method=MagicMock(),
                message="msg not found",
            )
            await dp.emit_startup(bot=bot, dispatcher=dp)
            await dp.emit_shutdown(bot=bot, dispatcher=dp)  # should not raise
            await container.close()  # type: ignore[union-attr]

    async def test_shutdown_skips_when_no_menu(self) -> None:
        with patch(
            "libs.common.provide_menu.provide_menu",
            new_callable=AsyncMock,
            return_value=None,
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp, _, container = _make_dp_with_redis()
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot, dispatcher=dp)
            await dp.emit_shutdown(bot=bot, dispatcher=dp)
            bot.delete_message.assert_not_awaited()
            await container.close()  # type: ignore[union-attr]
