"""Tests for TelegramErrorMiddleware."""

from unittest.mock import AsyncMock, patch

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)

from call_bot.middlewares.error_handler import TelegramErrorMiddleware


@pytest.fixture
def middleware() -> TelegramErrorMiddleware:
    return TelegramErrorMiddleware()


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
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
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

        with patch("call_bot.middlewares.error_handler.asyncio.sleep") as mock_sleep:
            result = await middleware(handler, event, data)

        mock_sleep.assert_awaited_once_with(5)
        assert result == "ok"
        assert handler.await_count == 2

    @pytest.mark.asyncio
    async def test_raises_on_second_retry_after(
        self,
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        exc = TelegramRetryAfter(
            method=None,  # type: ignore[arg-type]
            message="Flood control exceeded. Retry in 5 seconds",
            retry_after=5,
        )
        handler = AsyncMock(side_effect=exc)

        with (
            patch("call_bot.middlewares.error_handler.asyncio.sleep"),
            pytest.raises(TelegramRetryAfter),
        ):
            await middleware(handler, event, data)


class TestTelegramBadRequest:
    @pytest.mark.asyncio
    async def test_swallows_message_not_modified(
        self,
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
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
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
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
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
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
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        handler = AsyncMock(return_value="ok")

        result = await middleware(handler, event, data)

        assert result == "ok"
        handler.assert_awaited_once_with(event, data)

    @pytest.mark.asyncio
    async def test_propagates_non_telegram_errors(
        self,
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
        data: dict[str, object],
    ) -> None:
        handler = AsyncMock(side_effect=ValueError("unrelated"))

        with pytest.raises(ValueError, match="unrelated"):
            await middleware(handler, event, data)
