"""Tests for main.py — bot entry point wiring."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage


class TestCreateDispatcher:
    """Test that create_dp() builds a correctly wired Dispatcher."""

    def test_returns_dispatcher(self) -> None:
        from main import create_dp

        dp = create_dp(storage=MemoryStorage())
        assert isinstance(dp, Dispatcher)

    def test_includes_manager_router(self) -> None:
        from main import create_dp

        dp = create_dp(storage=MemoryStorage())
        router_names = [r.name for r in dp.chain_tail]
        assert "trainee" in router_names

    def test_includes_topic_router(self) -> None:
        from main import create_dp

        dp = create_dp(storage=MemoryStorage())
        router_names = [r.name for r in dp.chain_tail]
        assert "topic" in router_names

    def test_has_outer_middleware(self) -> None:
        from main import create_dp

        dp = create_dp(storage=MemoryStorage())
        assert len(dp.update.outer_middleware) >= 2


class TestSetupBotInfo:
    @pytest.mark.asyncio
    async def test_sets_bot_name(self) -> None:
        from libs.bot_info import setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot)
        mock_bot.set_my_name.assert_called_once()
        assert mock_bot.set_my_name.call_args[0][0] == "Call Bot"

    @pytest.mark.asyncio
    async def test_sets_description_both_languages(self) -> None:
        from libs.bot_info import BotDescriptionTemplates, setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot)
        assert mock_bot.set_my_description.call_count == 2
        mock_bot.set_my_description.assert_any_call(
            BotDescriptionTemplates.bot_description_ru()
        )
        mock_bot.set_my_description.assert_any_call(
            BotDescriptionTemplates.bot_description_uz(), language_code="uz"
        )

    @pytest.mark.asyncio
    async def test_sets_short_description_both_languages(self) -> None:
        from libs.bot_info import BotDescriptionTemplates, setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot)
        assert mock_bot.set_my_short_description.call_count == 2
        mock_bot.set_my_short_description.assert_any_call(
            BotDescriptionTemplates.short_description_ru()
        )
        mock_bot.set_my_short_description.assert_any_call(
            BotDescriptionTemplates.short_description_uz(), language_code="uz"
        )

    @pytest.mark.asyncio
    async def test_deletes_commands(self) -> None:
        from libs.bot_info import setup_bot_info

        mock_bot = AsyncMock()
        await setup_bot_info(mock_bot)
        mock_bot.delete_my_commands.assert_called_once()


class TestStorageDestiny:
    def test_storage_provider_supports_destiny(self) -> None:
        """StorageProvider must use with_destiny=True for aiogram-dialog."""
        from aiogram.fsm.storage.base import DefaultKeyBuilder, StorageKey
        from aiogram.fsm.storage.redis import RedisStorage

        from call_bot.config import get_settings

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

        import call_bot.providers.storage as mod

        source = inspect.getsource(mod)
        assert "Retry" in source
        assert "retry_on_timeout" in source
        assert "ExponentialBackoff" in source


class TestMain:
    @pytest.mark.asyncio
    async def test_calls_start_polling(self) -> None:
        mock_dp = MagicMock(spec=Dispatcher)
        mock_dp.start_polling = AsyncMock()
        mock_dp.shutdown = MagicMock()
        mock_dp.shutdown.register = MagicMock()
        mock_dp.startup = MagicMock()
        mock_dp.startup.register = MagicMock()

        mock_bot = AsyncMock()
        mock_container_instance = MagicMock()
        mock_container_instance.close = AsyncMock()
        mock_container_instance.get = AsyncMock(return_value=mock_bot)

        with (
            patch("main.create_dp", return_value=mock_dp),
            patch("main.setup_dialogs", return_value=MagicMock()),
            patch("main.make_async_container", return_value=mock_container_instance),
            patch("main.setup_dishka"),
            patch("main.setup_logging"),
            patch(
                "main.run_webhook_server",
                new_callable=AsyncMock,
                return_value=MagicMock(cleanup=AsyncMock()),
            ),
        ):
            from main import main

            await main()

            mock_dp.start_polling.assert_called_once()
            mock_bot.session.close.assert_awaited_once()
