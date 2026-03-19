"""Tests for LoggingContextMiddleware."""

from unittest.mock import AsyncMock

import pytest
import structlog
from aiogram.types import Update

from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware


@pytest.fixture
def middleware() -> LoggingContextMiddleware:
    return LoggingContextMiddleware()


@pytest.fixture(autouse=True)
def _clear_structlog_context() -> None:
    """Ensure clean structlog context for each test."""
    structlog.contextvars.clear_contextvars()


class TestLoggingContextMiddleware:
    @pytest.mark.asyncio
    async def test_binds_user_id(self, middleware: LoggingContextMiddleware) -> None:
        user = AsyncMock()
        user.id = 12345
        event = AsyncMock(spec=Update)
        event.event_type = "message"
        data: dict[str, object] = {"event_from_user": user}
        handler = AsyncMock(return_value=None)

        await middleware(handler, event, data)

        # Verify handler was called
        handler.assert_awaited_once_with(event, data)

    @pytest.mark.asyncio
    async def test_binds_context_during_handler(
        self,
        middleware: LoggingContextMiddleware,
    ) -> None:
        """Verify that user_id and update_type are bound while handler runs."""
        captured: dict[str, object] = {}

        async def capturing_handler(event: object, data: dict[str, object]) -> None:
            ctx = structlog.contextvars.get_contextvars()
            captured.update(ctx)

        user = AsyncMock()
        user.id = 42
        event = AsyncMock(spec=Update)
        event.event_type = "callback_query"
        data: dict[str, object] = {"event_from_user": user}

        await middleware(capturing_handler, event, data)

        assert captured["user_id"] == 42
        assert captured["update_type"] == "callback_query"

    @pytest.mark.asyncio
    async def test_clears_context_after_handler(
        self,
        middleware: LoggingContextMiddleware,
    ) -> None:
        user = AsyncMock()
        user.id = 42
        event = AsyncMock(spec=Update)
        event.event_type = "message"
        data: dict[str, object] = {"event_from_user": user}
        handler = AsyncMock(return_value=None)

        await middleware(handler, event, data)

        ctx = structlog.contextvars.get_contextvars()
        assert "user_id" not in ctx
        assert "update_type" not in ctx

    @pytest.mark.asyncio
    async def test_clears_context_on_error(
        self,
        middleware: LoggingContextMiddleware,
    ) -> None:
        user = AsyncMock()
        user.id = 42
        event = AsyncMock(spec=Update)
        event.event_type = "message"
        data: dict[str, object] = {"event_from_user": user}
        handler = AsyncMock(side_effect=ValueError("boom"))

        with pytest.raises(ValueError):
            await middleware(handler, event, data)

        ctx = structlog.contextvars.get_contextvars()
        assert "user_id" not in ctx

    @pytest.mark.asyncio
    async def test_handles_missing_user(
        self,
        middleware: LoggingContextMiddleware,
    ) -> None:
        """When event_from_user is None (channel post, etc.)."""
        captured: dict[str, object] = {}

        async def capturing_handler(event: object, data: dict[str, object]) -> None:
            ctx = structlog.contextvars.get_contextvars()
            captured.update(ctx)

        event = AsyncMock(spec=Update)
        event.event_type = "channel_post"
        data: dict[str, object] = {}  # no event_from_user

        await middleware(capturing_handler, event, data)

        assert captured.get("user_id") is None
        assert captured["update_type"] == "channel_post"
