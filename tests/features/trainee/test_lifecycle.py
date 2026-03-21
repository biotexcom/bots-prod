"""Tests for trainee feature startup lifecycle."""

from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage


class TestTraineeStartup:
    @pytest.mark.asyncio
    async def test_restores_active_pollers(self) -> None:
        mock_poller = AsyncMock()
        mock_container = AsyncMock()
        mock_container.get = AsyncMock(return_value=mock_poller)

        from call_bot.features.trainee import setup

        router = setup()
        dp = Dispatcher(storage=MemoryStorage())
        dp["dishka_container"] = mock_container
        dp.include_router(router)

        await dp.emit_startup(bot=AsyncMock(), dispatcher=dp)
        mock_poller.restore_active_pollers.assert_awaited_once()
