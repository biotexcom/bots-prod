"""Tests for ContentFilterMiddleware default-block (state=None) behaviour (Phase S9)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.enums import ContentType
from aiogram.types import Message

from libs.middleware import ContentFilterMiddleware


def _make_message(
    content_type: str = ContentType.TEXT,
    text: str | None = None,
    caption: str | None = None,
) -> MagicMock:
    msg = MagicMock()
    msg.__class__ = Message  # type: ignore[assignment]
    msg.content_type = content_type
    msg.text = text
    msg.caption = caption
    msg.chat.id = 123
    msg.chat.type = "private"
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
    """state=None means no FSM in progress -> any non-command message -> block."""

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
        mw = ContentFilterMiddleware(default_msg=lambda: "blocked")
        handler = AsyncMock()
        # Plain non-command text (or non-text content) -> blocked
        text_value = "hello" if content_type == ContentType.TEXT else None
        msg = _make_message(content_type, text=text_value)
        state = _make_state(None)

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        handler.assert_not_awaited()
        assert result is None
        msg.answer.assert_awaited_once_with("blocked")


@pytest.mark.asyncio(loop_scope="session")
class TestCommandBypass:
    """Commands (/-prefixed) bypass FSM-state content filtering."""

    async def test_slash_command_passes_through_when_state_none(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "blocked")
        handler = AsyncMock(return_value="dispatched")
        msg = _make_message(ContentType.TEXT, text="/start")
        state = _make_state(None)

        # Act
        result = await mw(handler, msg, {"state": state})

        # Assert
        assert result == "dispatched"
        handler.assert_awaited_once()
        msg.answer.assert_not_awaited()

    async def test_slash_command_passes_through_with_arbitrary_state(self) -> None:
        """Mid-FSM /commands take priority -- aiogram routes by Command filter."""
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "blocked")
        handler = AsyncMock(return_value="dispatched")
        msg = _make_message(ContentType.TEXT, text="/start")
        state = _make_state("SomeFlowSG:waiting_input")

        # Act
        result = await mw(handler, msg, {"state": state})

        # Assert
        assert result == "dispatched"
        handler.assert_awaited_once()

    async def test_caption_with_slash_passes_through(self) -> None:
        """A photo with a caption starting with / is treated as a command."""
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "blocked")
        handler = AsyncMock(return_value="dispatched")
        msg = _make_message(ContentType.PHOTO, caption="/upload")
        state = _make_state(None)

        # Act
        result = await mw(handler, msg, {"state": state})

        # Assert
        assert result == "dispatched"
        handler.assert_awaited_once()
