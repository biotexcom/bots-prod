"""Tests for ThrottleMiddleware — callback_query double-click protection."""

import asyncio
from contextlib import suppress
from unittest.mock import AsyncMock


class TestThrottleMiddleware:
    async def test_first_click_passes_through(self) -> None:
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)
        event = AsyncMock()
        event.from_user.id = 100
        event.data = "trainee:call:42"
        event.answer = AsyncMock()

        await mw(handler, event, {})

        handler.assert_awaited_once()
        event.answer.assert_not_awaited()

    async def test_concurrent_click_within_ttl_blocked(self) -> None:
        """Second click while first handler is still running is blocked."""
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        # Slow handler — stays running while second click arrives
        first_handler_running = asyncio.Event()
        proceed = asyncio.Event()

        async def slow_handler(event: object, data: object) -> None:
            first_handler_running.set()
            await proceed.wait()

        second_handler = AsyncMock(return_value=None)
        event = AsyncMock()
        event.from_user.id = 100
        event.data = "trainee:call:42"
        event.answer = AsyncMock()

        # Start first click — will block inside slow_handler
        task = asyncio.create_task(mw(slow_handler, event, {}))
        await first_handler_running.wait()  # First handler is now running

        # Second click arrives while first is still running
        event2 = AsyncMock()
        event2.from_user.id = 100
        event2.data = "trainee:call:42"
        event2.answer = AsyncMock()

        await mw(second_handler, event2, {})

        second_handler.assert_not_awaited()
        event2.answer.assert_awaited_once()

        # Let first handler finish
        proceed.set()
        await task

    async def test_sequential_click_after_handler_completes_passes(self) -> None:
        """After first handler finishes, same button can be clicked again."""
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)
        event = AsyncMock()
        event.from_user.id = 100
        event.data = "trainee:call:42"
        event.answer = AsyncMock()

        # First click — completes
        await mw(handler, event, {})
        handler.reset_mock()
        event.answer.reset_mock()

        # Second click after first completed — must pass through
        await mw(handler, event, {})

        handler.assert_awaited_once()
        event.answer.assert_not_awaited()

    async def test_different_buttons_not_blocked(self) -> None:
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)

        event1 = AsyncMock()
        event1.from_user.id = 100
        event1.data = "trainee:call:42"
        event1.answer = AsyncMock()

        event2 = AsyncMock()
        event2.from_user.id = 100
        event2.data = "trainee:contact:42"
        event2.answer = AsyncMock()

        await mw(handler, event1, {})
        await mw(handler, event2, {})

        assert handler.await_count == 2

    async def test_different_users_not_blocked(self) -> None:
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)

        event1 = AsyncMock()
        event1.from_user.id = 100
        event1.data = "trainee:call:42"
        event1.answer = AsyncMock()

        event2 = AsyncMock()
        event2.from_user.id = 200
        event2.data = "trainee:call:42"
        event2.answer = AsyncMock()

        await mw(handler, event1, {})
        await mw(handler, event2, {})

        assert handler.await_count == 2

    async def test_none_data_uses_empty_string_key(self) -> None:
        """event.data = None should not raise — falls back to empty string."""
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)
        event = AsyncMock()
        event.from_user.id = 100
        event.data = None
        event.answer = AsyncMock()

        # First click passes
        await mw(handler, event, {})
        assert handler.await_count == 1

    async def test_blocked_call_returns_none(self) -> None:
        """Blocked concurrent callback must return None."""
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        first_running = asyncio.Event()
        proceed = asyncio.Event()

        async def slow_handler(event: object, data: object) -> str:
            first_running.set()
            await proceed.wait()
            return "some_value"

        second_handler = AsyncMock(return_value="some_value")
        event = AsyncMock()
        event.from_user.id = 100
        event.data = "trainee:call:42"
        event.answer = AsyncMock()

        task = asyncio.create_task(mw(slow_handler, event, {}))
        await first_running.wait()

        event2 = AsyncMock()
        event2.from_user.id = 100
        event2.data = "trainee:call:42"
        event2.answer = AsyncMock()

        result = await mw(second_handler, event2, {})

        assert result is None

        proceed.set()
        await task

    async def test_key_removed_after_handler_exception(self) -> None:
        """Cache key is removed even if handler raises, allowing retry."""
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)

        async def failing_handler(event: object, data: object) -> None:
            raise ValueError("handler error")

        good_handler = AsyncMock(return_value=None)
        event = AsyncMock()
        event.from_user.id = 100
        event.data = "trainee:call:42"
        event.answer = AsyncMock()

        # First click — handler raises
        with suppress(ValueError):
            await mw(failing_handler, event, {})

        # Second click — must pass through (key was cleaned up in finally)
        await mw(good_handler, event, {})

        good_handler.assert_awaited_once()
