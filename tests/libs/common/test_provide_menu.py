"""Tests for shared provide_menu."""

from unittest.mock import AsyncMock, MagicMock

from aiogram import Dispatcher, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup
from dishka import Provider, Scope, make_async_container, provide
from redis.asyncio import Redis

from libs.common.provide_menu import provide_menu, register_menu_hooks


class _FakeRedisProvider(Provider):
    """Provide a fake Redis for tests."""

    def __init__(self, redis: AsyncMock) -> None:
        super().__init__()
        self._redis = redis

    @provide(scope=Scope.APP)
    def get_redis(self) -> Redis:
        return self._redis  # type: ignore[return-value]


def _make_fake_redis(get_returns: list[str | None] | str | None = None) -> AsyncMock:
    """Create a fake Redis with async get/set/delete."""
    fake = AsyncMock()
    fake.get = AsyncMock()
    fake.set = AsyncMock()
    fake.delete = AsyncMock()
    if isinstance(get_returns, list):
        fake.get.side_effect = get_returns
    else:
        fake.get.return_value = get_returns
    return fake


def _menu_kwargs() -> dict[str, object]:
    return {
        "group_id": -100123,
        "thread_id": 7,
        "header": "Hello",
        "keyboard": InlineKeyboardMarkup(inline_keyboard=[]),
        "log_prefix": "test",
    }


def _make_dp_with_redis(
    router: Router,
    fake_redis: AsyncMock,
) -> tuple[Dispatcher, object]:
    container = make_async_container(_FakeRedisProvider(fake_redis))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    dp["dishka_container"] = container
    return dp, container


class TestProvideMenu:
    async def test_sends_message_with_correct_params(self) -> None:
        mock_bot = AsyncMock()
        mock_bot.send_message.return_value = AsyncMock(message_id=42)
        keyboard = InlineKeyboardMarkup(inline_keyboard=[])
        result = await provide_menu(
            mock_bot,
            group_id=-100123,
            thread_id=7,
            header="Test header",
            keyboard=keyboard,
            log_prefix="test",
        )
        assert result == 42
        mock_bot.send_message.assert_called_once()
        kw = mock_bot.send_message.call_args.kwargs
        assert kw["chat_id"] == -100123
        assert kw["message_thread_id"] == 7
        assert kw["text"] == "Test header"

    async def test_returns_none_when_group_not_configured(self) -> None:
        mock_bot = AsyncMock()
        result = await provide_menu(
            mock_bot,
            group_id=None,
            thread_id=None,
            header="Test",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )
        assert result is None
        mock_bot.send_message.assert_not_called()


class TestRegisterMenuHooks:
    def test_registers_startup_and_shutdown(self) -> None:
        router = Router(name="test_menu")
        initial_startup = len(router.startup.handlers)
        initial_shutdown = len(router.shutdown.handlers)
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]
        assert len(router.startup.handlers) == initial_startup + 1
        assert len(router.shutdown.handlers) == initial_shutdown + 1

    async def test_startup_sends_menu_and_saves_to_redis(self) -> None:
        router = Router(name="test_menu_start")
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]

        fake_redis = _make_fake_redis(get_returns=None)
        dp, container = _make_dp_with_redis(router, fake_redis)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=99)

        await dp.emit_startup(bot=bot, dispatcher=dp)
        bot.send_message.assert_awaited_once()
        fake_redis.set.assert_awaited_once_with("menu:test", "99")
        await container.close()  # type: ignore[union-attr]

    async def test_startup_deletes_old_menu_from_redis(self) -> None:
        router = Router(name="test_menu_old")
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]

        fake_redis = _make_fake_redis(get_returns="55")
        dp, container = _make_dp_with_redis(router, fake_redis)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=99)

        await dp.emit_startup(bot=bot, dispatcher=dp)
        bot.delete_message.assert_awaited_once_with(-100123, 55)
        bot.send_message.assert_awaited_once()
        fake_redis.set.assert_awaited_once_with("menu:test", "99")
        await container.close()  # type: ignore[union-attr]

    async def test_shutdown_deletes_menu_and_redis_key(self) -> None:
        router = Router(name="test_menu_del")
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]

        fake_redis = _make_fake_redis(get_returns=[None, "99"])
        dp, container = _make_dp_with_redis(router, fake_redis)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=99)

        await dp.emit_startup(bot=bot, dispatcher=dp)
        await dp.emit_shutdown(bot=bot, dispatcher=dp)
        bot.delete_message.assert_awaited_once_with(-100123, 99)
        fake_redis.delete.assert_awaited_once_with("menu:test")
        await container.close()  # type: ignore[union-attr]

    async def test_shutdown_skips_when_no_menu(self) -> None:
        router = Router(name="test_menu_none")
        register_menu_hooks(
            router,
            group_id=None,
            thread_id=None,
            header="Hello",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )

        dp = Dispatcher(storage=MemoryStorage())
        dp.include_router(router)
        bot = AsyncMock()

        await dp.emit_startup(bot=bot, dispatcher=dp)
        await dp.emit_shutdown(bot=bot, dispatcher=dp)
        bot.delete_message.assert_not_awaited()

    async def test_shutdown_suppresses_telegram_error(self) -> None:
        router = Router(name="test_menu_err")
        register_menu_hooks(router, **_menu_kwargs())  # type: ignore[arg-type]

        fake_redis = _make_fake_redis(get_returns=[None, "99"])
        dp, container = _make_dp_with_redis(router, fake_redis)
        bot = AsyncMock()
        bot.send_message.return_value = AsyncMock(message_id=99)
        bot.delete_message.side_effect = TelegramAPIError(
            method=MagicMock(),
            message="msg not found",
        )

        await dp.emit_startup(bot=bot, dispatcher=dp)
        await dp.emit_shutdown(bot=bot, dispatcher=dp)  # should not raise
        fake_redis.delete.assert_awaited_once_with("menu:test")
        await container.close()  # type: ignore[union-attr]
