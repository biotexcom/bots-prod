"""Tests for dev lifecycle hooks."""

from unittest.mock import AsyncMock, MagicMock

from aiogram import Dispatcher, Router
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
            yield  # noqa: RET504 — make it an async generator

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
            yield  # noqa: RET504

        storage.redis.scan_iter = _scan_empty
        dp = Dispatcher(storage=MemoryStorage())
        register_redis_hook_globally(dp, storage)

        await dp.emit_startup(bot=AsyncMock())
        await dp.emit_shutdown(bot=AsyncMock())  # should not raise


class TestRegisterSeedsHookHandler:
    async def test_seeds_managers_when_seeds_exist(self) -> None:
        from call_bot.dev_hooks import register_seeds_hook_handler

        settings = MagicMock()
        settings.call.owner_telegram_id = 123
        settings.call.trainee_telegram_id = None

        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)

        router = Router(name="test_seed")
        register_seeds_hook_handler(router, settings)

        dp = Dispatcher(storage=MemoryStorage())
        dp["dishka_container"] = container
        dp.include_router(router)

        await dp.emit_startup(bot=AsyncMock(), dispatcher=dp)
        mock_service.seed_managers.assert_awaited_once()
        seeds = mock_service.seed_managers.call_args[0][0]
        assert len(seeds) == 1
        assert seeds[0].telegram_id == 123

    async def test_does_not_register_hooks_without_seeds(self) -> None:
        from call_bot.dev_hooks import register_seeds_hook_handler

        settings = MagicMock()
        settings.call.owner_telegram_id = None
        settings.call.trainee_telegram_id = None

        router = Router(name="test_no_seed")
        initial_count = len(router.startup.handlers)
        register_seeds_hook_handler(router, settings)
        assert len(router.startup.handlers) == initial_count

    async def test_shutdown_calls_cleanup(self) -> None:
        from call_bot.dev_hooks import register_seeds_hook_handler

        settings = MagicMock()
        settings.call.owner_telegram_id = 123
        settings.call.trainee_telegram_id = None

        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)

        router = Router(name="test_cleanup")
        register_seeds_hook_handler(router, settings)

        dp = Dispatcher(storage=MemoryStorage())
        dp["dishka_container"] = container
        dp.include_router(router)

        await dp.emit_startup(bot=AsyncMock(), dispatcher=dp)
        await dp.emit_shutdown(bot=AsyncMock(), dispatcher=dp)
        mock_service.cleanup.assert_awaited_once()

    async def test_shutdown_does_not_crash_on_cleanup_error(self) -> None:
        """Shutdown cleanup catches exceptions."""
        from call_bot.dev_hooks import register_seeds_hook_handler

        settings = MagicMock()
        settings.call.owner_telegram_id = 123
        settings.call.trainee_telegram_id = None

        mock_service = AsyncMock()
        mock_service.cleanup.side_effect = ConnectionError("DB down")
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)

        router = Router(name="test_cleanup_err")
        register_seeds_hook_handler(router, settings)

        dp = Dispatcher(storage=MemoryStorage())
        dp["dishka_container"] = container
        dp.include_router(router)

        await dp.emit_startup(bot=AsyncMock(), dispatcher=dp)
        await dp.emit_shutdown(bot=AsyncMock(), dispatcher=dp)  # should not raise
