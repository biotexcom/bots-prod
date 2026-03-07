"""Tests for ContentFilterMiddleware.

Placed on dialog sub-router — blocks ALL messages (any content type).
/start never reaches here (caught by start_router before dialog).
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.enums import ContentType
from aiogram.types import Message

from call_bot.features.trainee.middleware.content_filter import ContentFilterMiddleware


def _make_message(content_type: str = ContentType.TEXT) -> MagicMock:
    msg = MagicMock()
    msg.__class__ = Message  # type: ignore[assignment]
    msg.content_type = content_type
    msg.chat.id = 123
    msg.message_id = 100
    msg.answer = AsyncMock(return_value=MagicMock(message_id=200))
    msg.bot = MagicMock()
    return msg


@pytest.fixture
def handler() -> AsyncMock:
    return AsyncMock(return_value="handler_result")


class TestContentFilterMiddleware:
    @pytest.mark.asyncio
    async def test_text_message_blocked(self, handler: AsyncMock) -> None:
        """Any message reaching dialog is junk — text included."""
        mw = ContentFilterMiddleware(default_msg="blocked")
        msg = _make_message(ContentType.TEXT)

        with patch(
            "libs.middleware.content_filter.schedule_delete",
        ) as mock_delete:
            result = await mw(handler, msg, {})

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()
        mock_delete.assert_called_once()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "content_type",
        [
            ContentType.PHOTO,
            ContentType.VIDEO,
            ContentType.STICKER,
            ContentType.VOICE,
            ContentType.DOCUMENT,
            ContentType.VIDEO_NOTE,
        ],
    )
    async def test_non_text_blocked(
        self,
        handler: AsyncMock,
        content_type: str,
    ) -> None:
        mw = ContentFilterMiddleware(default_msg="blocked")
        msg = _make_message(content_type)

        with patch(
            "libs.middleware.content_filter.schedule_delete",
        ):
            result = await mw(handler, msg, {})

        handler.assert_not_called()
        assert result is None

    @pytest.mark.asyncio
    async def test_non_message_passes_through(self, handler: AsyncMock) -> None:
        """CallbackQuery (dialog buttons) pass through freely."""
        mw = ContentFilterMiddleware(default_msg="blocked")
        event = MagicMock()  # not a Message

        result = await mw(handler, event, {})

        handler.assert_called_once()
        assert result == "handler_result"
