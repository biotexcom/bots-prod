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


class TestRetryBranchGuarded:
    async def test_retry_stale_callback_swallowed(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        # F-C3: flood → sleep 17s → re-run → answerCallbackQuery «query is too
        # old» FROM THE RETRY must be swallowed at DEBUG, not raised.
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=None, message="flood", retry_after=17),  # type: ignore[arg-type]
                TelegramBadRequest(
                    method=None,  # type: ignore[arg-type]
                    message="query is too old and response timeout expired",
                ),
            ],
        )
        with patch("libs.middleware.dispatcher.error_handler.asyncio.sleep"):
            result = await middleware(handler, event, data)
        assert result is None
        assert handler.await_count == 2

    async def test_retry_forbidden_swallowed(
        self,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=None, message="flood", retry_after=5),  # type: ignore[arg-type]
                TelegramForbiddenError(method=None, message="Forbidden"),  # type: ignore[arg-type]
            ],
        )
        with patch("libs.middleware.dispatcher.error_handler.asyncio.sleep"):
            result = await middleware(handler, event, data)
        assert result is None

    async def test_retry_unexpected_bug_still_logged_swallowed(
        self,
        event: AsyncMock,
    ) -> None:
        middleware = TelegramErrorMiddleware()
        data = {"event_from_user": MagicMock(id=1), "bot": AsyncMock()}
        handler = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=None, message="flood", retry_after=5),  # type: ignore[arg-type]
                ValueError("bug in handler"),
            ],
        )
        with patch("libs.middleware.dispatcher.error_handler.asyncio.sleep"):
            result = await middleware(handler, event, data)
        assert result is None


class TestUnhandledError:
    """Unhandled exceptions are logged and swallowed (Sentry captures via logging)."""

    async def test_swallows_unhandled_exception(
        self,
        event: AsyncMock,
    ) -> None:
        middleware = TelegramErrorMiddleware()
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
        }

        handler = AsyncMock(side_effect=ValueError("broke"))
        result = await middleware(handler, event, data)
        assert result is None

    async def test_logs_unhandled_error(
        self,
        event: AsyncMock,
    ) -> None:
        """logger.exception called for unhandled errors (Sentry captures)."""
        middleware = TelegramErrorMiddleware()
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
        }
        handler = AsyncMock(side_effect=ValueError("unrelated"))

        with patch("libs.middleware.dispatcher.error_handler.logger") as mock_logger:
            await middleware(handler, event, data)
            mock_logger.exception.assert_called_once_with(
                "unhandled_error",
                user_id=111,
            )

    async def test_logs_none_user_id_when_no_user(
        self,
        event: AsyncMock,
    ) -> None:
        """user_id is None when event_from_user is not in data."""
        middleware = TelegramErrorMiddleware()
        data: dict[str, object] = {"bot": AsyncMock()}
        handler = AsyncMock(side_effect=ValueError("err"))

        with patch("libs.middleware.dispatcher.error_handler.logger") as mock_logger:
            await middleware(handler, event, data)
            mock_logger.exception.assert_called_once_with(
                "unhandled_error",
                user_id=None,
            )
