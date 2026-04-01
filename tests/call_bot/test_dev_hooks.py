"""Tests for dev lifecycle hooks."""

from unittest.mock import AsyncMock, MagicMock

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage


class TestRegisterRedisHookGlobally:
    def test_registers_startup_on_dp(self) -> None:
        from libs.dev.redis_hooks import register_redis_hook_globally

        dp = Dispatcher(storage=MemoryStorage())
        initial_count = len(dp.startup.handlers)
        register_redis_hook_globally(dp, MagicMock())
        assert len(dp.startup.handlers) == initial_count + 1

    def test_registers_shutdown_on_dp(self) -> None:
        from libs.dev.redis_hooks import register_redis_hook_globally

        dp = Dispatcher(storage=MemoryStorage())
        initial_count = len(dp.shutdown.handlers)
        register_redis_hook_globally(dp, MagicMock())
        assert len(dp.shutdown.handlers) == initial_count + 1

    async def test_startup_flushes_redis_and_preserves_menu(self) -> None:
        from libs.dev.redis_hooks import register_redis_hook_globally

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        storage.redis.get = AsyncMock(return_value=b"123")
        storage.redis.set = AsyncMock()

        async def _scan_iter(_pattern: str) -> AsyncMock:
            for key in [b"menu:call", b"menu:visa"]:
                yield key

        storage.redis.scan_iter = _scan_iter
        dp = Dispatcher(storage=MemoryStorage())
        register_redis_hook_globally(dp, storage)

        await dp.emit_startup(bot=AsyncMock())
        storage.redis.flushdb.assert_awaited_once()
        assert storage.redis.set.await_count == 2

    async def test_shutdown_flushes_redis(self) -> None:
        from libs.dev.redis_hooks import register_redis_hook_globally

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        storage.redis.get = AsyncMock(return_value=None)

        async def _scan_empty(_pattern: str) -> AsyncMock:
            return
            yield

        storage.redis.scan_iter = _scan_empty
        dp = Dispatcher(storage=MemoryStorage())
        register_redis_hook_globally(dp, storage)

        await dp.emit_startup(bot=AsyncMock())
        await dp.emit_shutdown(bot=AsyncMock())
        assert storage.redis.flushdb.await_count == 2

    async def test_shutdown_does_not_crash_on_error(self) -> None:
        """Shutdown catches exceptions and continues."""
        from libs.dev.redis_hooks import register_redis_hook_globally

        call_count = 0

        async def flushdb_side_effect() -> None:
            nonlocal call_count
            call_count += 1
            if call_count > 1:
                raise ConnectionError("Redis down")

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock(side_effect=flushdb_side_effect)
        storage.redis.get = AsyncMock(return_value=None)

        async def _scan_empty(_pattern: str) -> AsyncMock:
            return
            yield

        storage.redis.scan_iter = _scan_empty
        dp = Dispatcher(storage=MemoryStorage())
        register_redis_hook_globally(dp, storage)

        await dp.emit_startup(bot=AsyncMock())
        await dp.emit_shutdown(bot=AsyncMock())  # should not raise
