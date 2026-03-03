"""Tests for main.py — bot entry point wiring."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Dispatcher


class TestCreateDispatcher:
    """Test that create_dp() builds a correctly wired Dispatcher."""

    def test_returns_dispatcher(self) -> None:
        from main import create_dp

        dp = create_dp()
        assert isinstance(dp, Dispatcher)

    def test_has_redis_storage(self) -> None:
        from aiogram.fsm.storage.redis import RedisStorage

        from main import create_dp

        dp = create_dp()
        assert isinstance(dp.storage, RedisStorage)

    def test_includes_manager_router(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert "trainee" in router_names

    def test_includes_topic_router(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert "topic" in router_names

    def test_has_outer_middleware(self) -> None:
        from main import create_dp

        dp = create_dp()
        assert len(dp.update.outer_middleware) >= 2


class TestSetupBotInfo:
    @pytest.mark.asyncio
    async def test_sets_bot_name(self) -> None:
        from main import _setup_bot_info

        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_name.assert_called_once()
        assert mock_bot.set_my_name.call_args[0][0] == "Call Bot"

    @pytest.mark.asyncio
    async def test_sets_description(self) -> None:
        from main import _setup_bot_info

        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_sets_short_description(self) -> None:
        from main import _setup_bot_info

        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_short_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_sets_commands(self) -> None:
        from main import _setup_bot_info

        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_commands.assert_called_once()
        cmds = mock_bot.set_my_commands.call_args[0][0]
        commands = [c.command for c in cmds]
        assert "start" in commands
        assert "help" in commands


class TestStorageDestiny:
    def test_create_dp_storage_supports_destiny(self) -> None:
        """RedisStorage must use with_destiny=True for aiogram-dialog."""
        from aiogram.fsm.storage.base import StorageKey

        from main import create_dp

        dp = create_dp()
        key = StorageKey(bot_id=1, chat_id=1, user_id=1, destiny="aiogd:stack:main")
        # Should NOT raise ValueError
        dp.storage.key_builder.build(key, "data")


class TestMain:
    @pytest.mark.asyncio
    async def test_calls_start_polling(self) -> None:
        mock_dp = MagicMock(spec=Dispatcher)
        mock_dp.start_polling = AsyncMock()
        mock_dp.shutdown = MagicMock()
        mock_dp.shutdown.register = MagicMock()
        mock_dp.startup = MagicMock()
        mock_dp.startup.register = MagicMock()

        mock_container_instance = MagicMock()
        mock_container_instance.close = AsyncMock()
        mock_container_instance.get = AsyncMock(return_value=MagicMock())

        with (
            patch("main.create_dp", return_value=mock_dp),
            patch("main.setup_dialogs", return_value=MagicMock()),
            patch("main.make_async_container", return_value=mock_container_instance),
            patch("main.setup_dishka"),
            patch("main.setup_logging"),
            patch("main.Bot") as mock_bot_cls,
            patch(
                "main.run_webhook_server",
                new_callable=AsyncMock,
                return_value=MagicMock(cleanup=AsyncMock()),
            ),
        ):
            mock_bot_cls.return_value = MagicMock()

            from main import main

            await main()

            mock_dp.start_polling.assert_called_once()
