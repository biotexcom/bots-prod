"""Tests for TelegramErrorMiddleware."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)

from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware


@pytest.fixture
def event() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def data() -> dict[str, object]:
    return {}


class TestTelegramRetryAfter:
    @pytest.mark.asyncio
    async def test_retries_once_after_sleep(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=[
                TelegramRetryAfter(
                    method=None,  # type: ignore[arg-type]
                    message="Flood control exceeded. Retry in 5 seconds",
                    retry_after=5,
                ),
                "ok",
            ],
        )

        sleep = "libs.middleware.dispatcher.error_handler.asyncio.sleep"
        with patch(sleep) as mock_sleep:
            result = await middleware(handler, event, data)

        mock_sleep.assert_awaited_once_with(5)
        assert result == "ok"
        assert handler.await_count == 2

    @pytest.mark.asyncio
    async def test_raises_on_second_retry_after(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        middleware = TelegramErrorMiddleware()
        exc = TelegramRetryAfter(
            method=None,  # type: ignore[arg-type]
            message="Flood control exceeded. Retry in 5 seconds",
            retry_after=5,
        )
        handler = AsyncMock(side_effect=exc)

        with (
            patch("libs.middleware.dispatcher.error_handler.asyncio.sleep"),
            pytest.raises(TelegramRetryAfter),
        ):
            await middleware(handler, event, data)


class TestTelegramBadRequest:
    @pytest.mark.asyncio
    async def test_swallows_message_not_modified(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=TelegramBadRequest(
                method=None,  # type: ignore[arg-type]
                message="Bad Request: message is not modified",
            ),
        )

        result = await middleware(handler, event, data)

        assert result is None

    @pytest.mark.asyncio
    async def test_raises_other_bad_requests(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=TelegramBadRequest(
                method=None,  # type: ignore[arg-type]
                message="Bad Request: chat not found",
            ),
        )

        with pytest.raises(TelegramBadRequest):
            await middleware(handler, event, data)


class TestTelegramForbiddenError:
    @pytest.mark.asyncio
    async def test_swallows_forbidden_error(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=TelegramForbiddenError(
                method=None,  # type: ignore[arg-type]
                message="Forbidden: bot was blocked by the user",
            ),
        )

        result = await middleware(handler, event, data)

        assert result is None


class TestNormalFlow:
    @pytest.mark.asyncio
    async def test_passes_through_on_success(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(return_value="ok")

        result = await middleware(handler, event, data)

        assert result == "ok"
        handler.assert_awaited_once_with(event, data)


class TestErrorNotification:
    """Unhandled exceptions send error message via notify callback."""

    @pytest.mark.asyncio
    async def test_sends_to_notify_callback(
        self,
        event: AsyncMock,
    ) -> None:
        notify = AsyncMock()
        middleware = TelegramErrorMiddleware(notify=notify)
        bot = AsyncMock()
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": bot,
        }

        exc = ValueError("something broke")
        handler = AsyncMock(side_effect=exc)
        await middleware(handler, event, data)

        notify.assert_awaited_once_with(bot, exc, 111)

    @pytest.mark.asyncio
    async def test_no_notify_callback(
        self,
        event: AsyncMock,
    ) -> None:
        middleware = TelegramErrorMiddleware()
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
        }

        handler = AsyncMock(side_effect=ValueError("broke"))
        # Should not raise — no notify callback, just swallows
        result = await middleware(handler, event, data)
        assert result is None

    @pytest.mark.asyncio
    async def test_notification_failure_does_not_crash(
        self,
        event: AsyncMock,
    ) -> None:
        notify = AsyncMock(side_effect=Exception("notify failed"))
        middleware = TelegramErrorMiddleware(notify=notify)
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
        }

        handler = AsyncMock(side_effect=ValueError("original error"))
        # Should not raise -- notification failure is suppressed
        await middleware(handler, event, data)

    @pytest.mark.asyncio
    async def test_swallows_exception_for_user(
        self,
        event: AsyncMock,
    ) -> None:
        """Unhandled exception is swallowed -- user sees no crash."""
        middleware = TelegramErrorMiddleware()
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
        }

        handler = AsyncMock(side_effect=ValueError("unrelated"))
        # Does NOT raise -- middleware swallows
        result = await middleware(handler, event, data)
        assert result is None
