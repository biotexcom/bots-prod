"""Tests for universal ContentFilterMiddleware."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.types import Message

from libs.middleware import ContentFilterMiddleware, ContentRule


def _make_message(content_type: str = "text") -> MagicMock:
    """Create a MagicMock that passes isinstance(event, Message)."""
    msg = MagicMock()
    msg.__class__ = Message  # type: ignore[assignment]
    msg.content_type = content_type
    msg.chat.id = 123
    msg.message_id = 456
    msg.bot = MagicMock()
    msg.answer = AsyncMock(return_value=MagicMock(message_id=789))
    return msg


def _make_state(state_value: str | None = None) -> MagicMock:
    state = MagicMock()
    state.get_state = AsyncMock(return_value=state_value)
    return state


@pytest.mark.asyncio(loop_scope="session")
class TestBlockAllMode:
    """rules=None -> block every message."""

    async def test_blocks_message(self) -> None:
        mw = ContentFilterMiddleware(default_msg="blocked")
        handler = AsyncMock()
        msg = _make_message()
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {})
        assert result is None
        handler.assert_not_awaited()
        msg.answer.assert_awaited_once_with("blocked")

    async def test_passes_callback_query(self) -> None:
        mw = ContentFilterMiddleware(default_msg="blocked")
        handler = AsyncMock(return_value="ok")
        cbq = MagicMock(spec=[])  # Not a Message
        result = await mw(handler, cbq, {})
        assert result == "ok"
        handler.assert_awaited_once()


@pytest.mark.asyncio(loop_scope="session")
class TestFsmRulesMode:
    """rules={...} -> FSM-based filtering."""

    async def test_no_state_blocks_with_default(self) -> None:
        rules = {"SomeState:step": ContentRule(frozenset({"text"}), "wrong")}
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock()
        msg = _make_message()
        state = _make_state(None)
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})
        assert result is None
        msg.answer.assert_awaited_once_with("use buttons")

    async def test_state_with_no_rule_passes_through(self) -> None:
        rules = {"SomeState:step": ContentRule(frozenset({"text"}), "wrong")}
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock(return_value="ok")
        msg = _make_message()
        state = _make_state("OtherState:step")
        result = await mw(handler, msg, {"state": state})
        assert result == "ok"

    async def test_allowed_content_type_passes(self) -> None:
        rules = {
            "TopicSG:waiting_csv": ContentRule(frozenset({"document"}), "send csv")
        }
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock(return_value="ok")
        msg = _make_message(content_type="document")
        state = _make_state("TopicSG:waiting_csv")
        result = await mw(handler, msg, {"state": state})
        assert result == "ok"

    async def test_wrong_content_type_blocks(self) -> None:
        rules = {
            "TopicSG:waiting_csv": ContentRule(frozenset({"document"}), "send csv")
        }
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock()
        msg = _make_message(content_type="text")
        state = _make_state("TopicSG:waiting_csv")
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})
        assert result is None
        msg.answer.assert_awaited_once_with("send csv")

    async def test_photo_allowed_in_passport_state(self) -> None:
        rules = {
            "TopicSG:waiting_passport_photo": ContentRule(
                frozenset({"photo", "document"}), "send photo"
            )
        }
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock(return_value="ok")
        msg = _make_message(content_type="photo")
        state = _make_state("TopicSG:waiting_passport_photo")
        result = await mw(handler, msg, {"state": state})
        assert result == "ok"
