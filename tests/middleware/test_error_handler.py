"""Tests for TelegramErrorMiddleware."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)

from call_bot.config import Settings
from call_bot.middleware.error_handler import TelegramErrorMiddleware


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

        with patch("call_bot.middleware.error_handler.asyncio.sleep") as mock_sleep:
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
            patch("call_bot.middleware.error_handler.asyncio.sleep"),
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


class TestErrorNotification:
    """Unhandled exceptions send error message to error topic."""

    @pytest.mark.asyncio
    async def test_sends_to_error_topic(
        self,
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
    ) -> None:
        bot = AsyncMock()
        settings = Settings(
            bot_token="test",
            supabase_url="http://x",
            supabase_key="k",
            debug=True,
            owner_group_id=-1001234,
            error_topic_id=797,
        )
        container = AsyncMock()
        container.get = AsyncMock(return_value=settings)
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": bot,
            "dishka_container": container,
        }

        handler = AsyncMock(side_effect=ValueError("something broke"))
        await middleware(handler, event, data)

        bot.send_message.assert_called_once()
        call_args = bot.send_message.call_args
        assert call_args.kwargs["chat_id"] == -1001234
        assert call_args.kwargs["message_thread_id"] == 797
        assert "ValueError" in call_args.kwargs["text"]
        assert "something broke" in call_args.kwargs["text"]

    @pytest.mark.asyncio
    async def test_no_error_topic_configured(
        self,
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
    ) -> None:
        bot = AsyncMock()
        settings = Settings(
            bot_token="test",
            supabase_url="http://x",
            supabase_key="k",
            debug=True,
            owner_group_id=None,
            error_topic_id=None,
        )
        container = AsyncMock()
        container.get = AsyncMock(return_value=settings)
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": bot,
            "dishka_container": container,
        }

        handler = AsyncMock(side_effect=ValueError("broke"))
        await middleware(handler, event, data)

        bot.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_notification_failure_does_not_crash(
        self,
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
    ) -> None:
        bot = AsyncMock()
        bot.send_message.side_effect = Exception("send failed")
        settings = Settings(
            bot_token="test",
            supabase_url="http://x",
            supabase_key="k",
            debug=True,
            owner_group_id=-100,
            error_topic_id=1,
        )
        container = AsyncMock()
        container.get = AsyncMock(return_value=settings)
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": bot,
            "dishka_container": container,
        }

        handler = AsyncMock(side_effect=ValueError("original error"))
        # Should not raise -- notification failure is suppressed
        await middleware(handler, event, data)

    @pytest.mark.asyncio
    async def test_swallows_exception_for_user(
        self,
        middleware: TelegramErrorMiddleware,
        event: AsyncMock,
    ) -> None:
        """Unhandled exception is swallowed -- user sees no crash."""
        container = AsyncMock()
        container.get = AsyncMock(
            return_value=Settings(
                bot_token="t",
                supabase_url="http://x",
                supabase_key="k",
                debug=True,
                owner_group_id=None,
            )
        )
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
            "dishka_container": container,
        }

        handler = AsyncMock(side_effect=ValueError("unrelated"))
        # Does NOT raise -- middleware swallows
        result = await middleware(handler, event, data)
        assert result is None
