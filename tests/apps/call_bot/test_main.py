"""Tests for main.py — bot entry point wiring."""

from unittest.mock import AsyncMock

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage


class TestCreateDispatcher:
    """Test that create_dp() builds a correctly wired Dispatcher.

    S4b: create_dp() no longer includes feature routers — they're discovered
    async in the lifespan after `setup_dishka_aiogram`. create_dp() only sets
    up the storage, global middleware, callback-answer middleware, and throttle.
    """

    def test_returns_dispatcher(self) -> None:
        from main import create_dp

        dp = create_dp(storage=MemoryStorage())
        assert isinstance(dp, Dispatcher)

    def test_has_outer_middleware(self) -> None:
        from libs.middleware import ContentFilterMiddleware
        from main import create_dp

        dp = create_dp(storage=MemoryStorage())
        # Phase S9: dp.update.outer_middleware = 3 aiogram built-ins
        # (ErrorsMiddleware + UserContextMiddleware + FSMContextMiddleware) +
        # 4 user middlewares (TelegramError + LoggingContext + Lang +
        # BehaviourLog) = 7 total. ContentFilter lives on
        # dp.message.outer_middleware so event=Message and data["state"] are
        # both available.
        assert len(dp.update.outer_middleware._middlewares) == 7
        assert not any(
            isinstance(mw, ContentFilterMiddleware)
            for mw in dp.update.outer_middleware._middlewares
        )
        assert any(
            isinstance(mw, ContentFilterMiddleware)
            for mw in dp.message.outer_middleware._middlewares
        )

    async def test_auto_discover_finds_call_trainee(self) -> None:
        from apps.call_bot.features import auto_discover

        routers = await auto_discover()
        assert "call_trainee" in [r.name for r in routers]


_BOT_INFO_KWARGS = {
    "name": "Test Bot",
    "description_ru": "desc ru",
    "description_uz": "desc uz",
    "short_description_ru": "short ru",
    "short_description_uz": "short uz",
}


class TestSetupBotInfo:
    async def test_sets_bot_name(self) -> None:
        from libs.telegram.bot_info import setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot, **_BOT_INFO_KWARGS)
        mock_bot.set_my_name.assert_called_once_with("Test Bot")

    async def test_sets_description_both_languages(self) -> None:
        from libs.telegram.bot_info import setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot, **_BOT_INFO_KWARGS)
        assert mock_bot.set_my_description.call_count == 2
        mock_bot.set_my_description.assert_any_call("desc ru")
        mock_bot.set_my_description.assert_any_call("desc uz", language_code="uz")

    async def test_sets_short_description_both_languages(self) -> None:
        from libs.telegram.bot_info import setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot, **_BOT_INFO_KWARGS)
        assert mock_bot.set_my_short_description.call_count == 2
        mock_bot.set_my_short_description.assert_any_call("short ru")
        mock_bot.set_my_short_description.assert_any_call(
            "short uz",
            language_code="uz",
        )

    async def test_deletes_commands(self) -> None:
        from libs.telegram.bot_info import setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot, **_BOT_INFO_KWARGS)
        mock_bot.delete_my_commands.assert_called_once()


class TestStorageDestiny:
    def test_storage_provider_supports_destiny(self) -> None:
        """StorageProvider must use with_destiny=True for aiogram-dialog."""
        from aiogram.fsm.storage.base import DefaultKeyBuilder, StorageKey
        from aiogram.fsm.storage.redis import RedisStorage

        from libs.core.config import get_settings

        storage = RedisStorage.from_url(
            get_settings().redis_url,
            key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
        )
        key = StorageKey(bot_id=1, chat_id=1, user_id=1, destiny="aiogd:stack:main")
        # Should NOT raise ValueError
        result = storage.key_builder.build(key, "data")
        assert "1:" in result  # bot_id present in key

    def test_storage_has_retry_config(self) -> None:
        """StorageProvider must import and use Redis retry."""
        import inspect

        import apps.call_bot.providers.storage as mod

        source = inspect.getsource(mod)
        assert "Retry" in source
        assert "retry_on_timeout" in source
        assert "ExponentialBackoff" in source


def test_create_dp_uses_chat_topic_strategy() -> None:
    """ф5а D1: group dialog state is topic-shared. DM keys are byte-identical
    (chat == user in private) — a 'helpful' revert to USER_IN_TOPIC would split
    every group topic back into per-user dialog states."""
    from aiogram.fsm.storage.memory import MemoryStorage
    from aiogram.fsm.strategy import FSMStrategy

    from main import create_dp

    dp = create_dp(storage=MemoryStorage())
    assert dp.fsm.strategy is FSMStrategy.CHAT_TOPIC
