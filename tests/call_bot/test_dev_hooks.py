"""Tests for dev lifecycle hooks."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage


class TestRegisterDevHooks:
    def test_registers_startup_on_dp(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        dp = Dispatcher(storage=MemoryStorage())
        initial_count = len(dp.startup.handlers)
        register_dev_hooks(dp, MagicMock(), MagicMock(), MagicMock())
        assert len(dp.startup.handlers) == initial_count + 1

    def test_registers_shutdown_on_dp(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        dp = Dispatcher(storage=MemoryStorage())
        initial_count = len(dp.shutdown.handlers)
        register_dev_hooks(dp, MagicMock(), MagicMock(), MagicMock())
        assert len(dp.shutdown.handlers) == initial_count + 1


class TestDevStartup:
    @pytest.mark.asyncio
    async def test_flushes_redis(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        settings = MagicMock()
        settings.call.owner_telegram_id = None
        settings.call.trainee_telegram_id = None
        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, AsyncMock(), settings)

        await dp.emit_startup(bot=AsyncMock())
        storage.redis.flushdb.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_flushes_redis_even_without_seeds(self) -> None:
        """Redis is always flushed in debug mode, regardless of seeds."""
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        settings = MagicMock()
        settings.call.owner_telegram_id = None
        settings.call.trainee_telegram_id = None
        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, AsyncMock(), settings)

        await dp.emit_startup(bot=AsyncMock())
        storage.redis.flushdb.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_seeds_managers_when_seeds_exist(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)
        settings = MagicMock()
        settings.call.owner_telegram_id = 123
        settings.call.trainee_telegram_id = None

        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, container, settings)

        await dp.emit_startup(bot=AsyncMock())
        mock_service.seed_managers.assert_awaited_once()
        seeds = mock_service.seed_managers.call_args[0][0]
        assert len(seeds) == 1
        assert seeds[0].telegram_id == 123


class TestDevShutdown:
    @pytest.mark.asyncio
    async def test_cleanup_and_flush(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)
        settings = MagicMock()
        settings.call.owner_telegram_id = 123
        settings.call.trainee_telegram_id = None

        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, container, settings)

        await dp.emit_startup(bot=AsyncMock())
        await dp.emit_shutdown(bot=AsyncMock())
        mock_service.cleanup.assert_awaited_once()
        assert storage.redis.flushdb.await_count == 2

    @pytest.mark.asyncio
    async def test_shutdown_does_not_crash_on_error(self) -> None:
        """Shutdown catches exceptions and continues."""
        from call_bot.dev_hooks import register_dev_hooks

        call_count = 0

        async def flushdb_side_effect() -> None:
            nonlocal call_count
            call_count += 1
            if call_count > 1:
                raise ConnectionError("Redis down")

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock(side_effect=flushdb_side_effect)
        settings = MagicMock()
        settings.call.owner_telegram_id = None
        settings.call.trainee_telegram_id = None

        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, AsyncMock(), settings)

        await dp.emit_startup(bot=AsyncMock())
        await dp.emit_shutdown(bot=AsyncMock())
