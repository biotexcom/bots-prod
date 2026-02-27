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

    def test_has_memory_storage(self) -> None:
        from aiogram.fsm.storage.memory import MemoryStorage

        from main import create_dp

        dp = create_dp()
        assert isinstance(dp.storage, MemoryStorage)

    def test_includes_manager_dialog(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert "manager_dialog" in router_names

    def test_includes_admin_router(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert "admin_upload" in router_names

    def test_includes_manager_start_router(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert "manager_start" in router_names

    def test_has_outer_middleware(self) -> None:
        from main import create_dp

        dp = create_dp()
        assert len(dp.update.outer_middleware) >= 2


class TestCreateContainer:
    @pytest.mark.asyncio
    async def test_provides_settings(self) -> None:
        from dishka import AsyncContainer

        from call_bot.config import Settings
        from main import create_container

        container = create_container()
        assert isinstance(container, AsyncContainer)
        async with container() as req:
            settings = await req.get(Settings)
            assert isinstance(settings, Settings)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_batch_service(self) -> None:
        from call_bot.services.batch_service import BatchService
        from main import create_container

        container = create_container()
        async with container() as req:
            svc = await req.get(BatchService)
            assert isinstance(svc, BatchService)
        await container.close()


class TestMain:
    @pytest.mark.asyncio
    async def test_calls_start_polling(self) -> None:
        mock_dp = MagicMock(spec=Dispatcher)
        mock_dp.start_polling = AsyncMock()
        mock_dp.shutdown = MagicMock()
        mock_dp.shutdown.register = MagicMock()

        with (
            patch("main.create_dp", return_value=mock_dp),
            patch("main.create_container") as mock_container,
            patch("main.setup_dishka"),
            patch("main.setup_logging"),
            patch("main.Bot") as mock_bot_cls,
        ):
            mock_container.return_value = MagicMock()
            mock_container.return_value.close = AsyncMock()
            mock_bot_cls.return_value = MagicMock()

            from main import main

            await main()

            mock_dp.start_polling.assert_called_once()
