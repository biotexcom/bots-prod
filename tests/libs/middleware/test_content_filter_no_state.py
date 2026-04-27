"""Tests for ContentFilterMiddleware default-block (state=None) behaviour (Phase S9)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.enums import ContentType
from aiogram.types import Message

from libs.middleware import ContentFilterMiddleware


def _make_message(content_type: str = ContentType.TEXT) -> MagicMock:
    msg = MagicMock()
    msg.__class__ = Message  # type: ignore[assignment]
    msg.content_type = content_type
    msg.chat.id = 123
    msg.message_id = 100
    msg.answer = AsyncMock(return_value=MagicMock(message_id=200))
    msg.bot = MagicMock()
    return msg


def _make_state(state_value: str | None = None) -> MagicMock:
    state = MagicMock()
    state.get_state = AsyncMock(return_value=state_value)
    return state


@pytest.mark.asyncio(loop_scope="session")
class TestStateNoneBlocksAll:
    """state=None means no FSM in progress -> any message is junk -> block."""

    @pytest.mark.parametrize(
        "content_type",
        [
            ContentType.TEXT,
            ContentType.PHOTO,
            ContentType.VIDEO,
            ContentType.STICKER,
            ContentType.VOICE,
            ContentType.DOCUMENT,
            ContentType.VIDEO_NOTE,
        ],
    )
    async def test_blocks_every_content_type(self, content_type: str) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg="blocked")
        handler = AsyncMock()
        msg = _make_message(content_type)
        state = _make_state(None)

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        handler.assert_not_awaited()
        assert result is None
        msg.answer.assert_awaited_once_with("blocked")
