"""Tests for universal ContentFilterMiddleware (Phase S9 API)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.types import Message

from libs.core.i18n import _lang_var
from libs.middleware import ContentFilterMiddleware, ContentRule
from libs.templates.content_filter import ContentFilterTemplates


def _make_message(content_type: str = "text") -> MagicMock:
    msg = MagicMock()
    msg.__class__ = Message  # type: ignore[assignment]
    msg.content_type = content_type
    # Plain non-command payload -- subject to FSM-state content filtering.
    msg.text = "hello" if content_type == "text" else None
    msg.caption = None
    msg.chat.id = 123
    msg.chat.type = "private"
    msg.message_id = 456
    msg.bot = MagicMock()
    msg.answer = AsyncMock(return_value=MagicMock(message_id=789))
    return msg


def _make_state(state_value: str | None = None) -> MagicMock:
    state = MagicMock()
    state.get_state = AsyncMock(return_value=state_value)
    return state


@pytest.mark.asyncio(loop_scope="session")
class TestFsmRulesMode:
    """state=None blocks; rules apply by FSM state; pass-through otherwise."""

    async def test_no_state_blocks_with_default(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        mw.register("SomeState:step", ContentRule(frozenset({"text"}), lambda: "wrong"))
        handler = AsyncMock()
        msg = _make_message()
        state = _make_state(None)

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        assert result is None
        handler.assert_not_awaited()
        msg.answer.assert_awaited_once_with("use buttons")

    async def test_state_with_no_rule_blocks_with_default(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        mw.register("SomeState:step", ContentRule(frozenset({"text"}), lambda: "wrong"))
        handler = AsyncMock()
        msg = _make_message()
        state = _make_state("OtherState:step")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        assert result is None
        handler.assert_not_awaited()
        msg.answer.assert_awaited_once_with("use buttons")

    async def test_allowed_content_type_passes(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        mw.register(
            "TopicSG:waiting_csv",
            ContentRule(frozenset({"document"}), lambda: "send csv"),
        )
        handler = AsyncMock(return_value="ok")
        msg = _make_message(content_type="document")
        state = _make_state("TopicSG:waiting_csv")

        # Act
        result = await mw(handler, msg, {"state": state})

        # Assert
        assert result == "ok"

    async def test_wrong_content_type_blocks(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        mw.register(
            "TopicSG:waiting_csv",
            ContentRule(frozenset({"document"}), lambda: "send csv"),
        )
        handler = AsyncMock()
        msg = _make_message(content_type="text")
        state = _make_state("TopicSG:waiting_csv")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        assert result is None
        msg.answer.assert_awaited_once_with("send csv")

    async def test_photo_allowed_in_passport_state(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        mw.register(
            "TopicSG:waiting_passport_photo",
            ContentRule(frozenset({"photo", "document"}), lambda: "send photo"),
        )
        handler = AsyncMock(return_value="ok")
        msg = _make_message(content_type="photo")
        state = _make_state("TopicSG:waiting_passport_photo")

        # Act
        result = await mw(handler, msg, {"state": state})

        # Assert
        assert result == "ok"

    async def test_callback_query_passes_through(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        handler = AsyncMock(return_value="ok")
        cbq = MagicMock(spec=[])  # not a Message

        # Act
        result = await mw(handler, cbq, {})

        # Assert
        assert result == "ok"
        handler.assert_awaited_once()


@pytest.mark.asyncio(loop_scope="session")
class TestLanguageResolvedAtSendTime:
    """error_msg is resolved per-request, honoring _lang_var (Group B)."""

    async def test_block_sends_uzbek_when_lang_uz(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(
            default_msg=ContentFilterTemplates.use_menu_buttons
        )
        mw.register(
            "SomeState:step",
            ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text),
        )
        handler = AsyncMock()
        msg = _make_message(content_type="photo")
        state = _make_state("SomeState:step")
        _lang_var.set("uz")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            await mw(handler, msg, {"state": state})

        # Assert — the Uzbek branch of send_text().
        msg.answer.assert_awaited_once_with("✍️ Iltimos, matn yuboring")

    async def test_block_sends_russian_when_lang_ru(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(
            default_msg=ContentFilterTemplates.use_menu_buttons
        )
        mw.register(
            "SomeState:step",
            ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text),
        )
        handler = AsyncMock()
        msg = _make_message(content_type="photo")
        state = _make_state("SomeState:step")
        _lang_var.set("ru")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            await mw(handler, msg, {"state": state})

        # Assert
        msg.answer.assert_awaited_once_with("✍️ Отправь текстом, пожалуйста")

    async def test_reregister_same_method_reference_is_idempotent(self) -> None:
        # Arrange — same bound staticmethod reference → equal ContentRule → no raise.
        mw = ContentFilterMiddleware(
            default_msg=ContentFilterTemplates.use_menu_buttons
        )
        rule = ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text)

        # Act + Assert
        mw.register("S:step", rule)
        mw.register("S:step", rule)  # must NOT raise
        assert mw._rules == {"S:step": rule}
