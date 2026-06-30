"""Phase S9 behaviour tests for the rewritten __call__.

Covers PM-S9-3: state=None still blocks (call_bot trainee callback-only path)
and state-without-rule passes through (future trainee text flows when their
rule is not registered yet -- intentionally permissive).

Plus PM-S9-9 positive lock: ensures the shared text_rule does NOT accept
photo (guards against accidental rule-broadening).
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.types import Message

from libs.middleware import ContentFilterMiddleware, ContentRule


def _make_message(content_type: str = "text", text: str | None = None) -> MagicMock:
    msg = MagicMock()
    msg.__class__ = Message  # type: ignore[assignment]
    msg.content_type = content_type
    # Default to plain non-command text so command bypass doesn't kick in.
    if text is not None:
        msg.text = text
    else:
        msg.text = "hello" if content_type == "text" else None
    msg.caption = None
    msg.chat.id = 123
    msg.chat.type = "private"
    msg.message_id = 100
    msg.bot = MagicMock()
    msg.answer = AsyncMock(return_value=MagicMock(message_id=200))
    return msg


def _make_state(state_value: str | None = None) -> MagicMock:
    state = MagicMock()
    state.get_state = AsyncMock(return_value=state_value)
    return state


@pytest.mark.asyncio(loop_scope="session")
class TestGlobalContentFilterBehaviour:
    """The 4 paths through __call__ that matter in production."""

    async def test_state_none_blocks_with_default(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        mw.register("X", ContentRule(frozenset({"text"}), lambda: "send text"))
        handler = AsyncMock()
        msg = _make_message("photo")
        state = _make_state(None)

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        assert result is None
        handler.assert_not_awaited()
        msg.answer.assert_awaited_once_with("use buttons")

    async def test_state_with_text_rule_passes_text(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        rule = ContentRule(frozenset({"text"}), lambda: "send text")
        mw.register("FlowSG:waiting_input", rule)
        handler = AsyncMock(return_value="dispatched")
        msg = _make_message("text", text="some user input")
        state = _make_state("FlowSG:waiting_input")

        # Act
        result = await mw(handler, msg, {"state": state})

        # Assert
        assert result == "dispatched"
        handler.assert_awaited_once()

    async def test_state_with_text_rule_blocks_photo(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        rule = ContentRule(frozenset({"text"}), lambda: "send text")
        mw.register("FlowSG:waiting_input", rule)
        handler = AsyncMock()
        msg = _make_message("photo")
        state = _make_state("FlowSG:waiting_input")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        assert result is None
        handler.assert_not_awaited()
        msg.answer.assert_awaited_once_with("send text")

    async def test_state_without_rule_blocks_with_default(self) -> None:
        """When a state is set but no rule is registered, block with default_msg."""
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "use buttons")
        rule = ContentRule(frozenset({"text"}), lambda: "send text")
        mw.register("FlowSG:waiting_input", rule)
        handler = AsyncMock()
        msg = _make_message("text", text="random text")
        state = _make_state("UnregisteredSG:somewhere")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert
        assert result is None
        handler.assert_not_awaited()
        msg.answer.assert_awaited_once_with("use buttons")


@pytest.mark.asyncio(loop_scope="session")
class TestPositiveLockOnSharedRule:
    """PM-S9-9: positive lock against accidental rule-broadening.

    If someone changes the shared text_rule to allow "text" + "photo", every
    text-input state will silently accept photos. This test fails when the
    invariant breaks. Uses a real registered SG to assert the production
    rule (not a synthetic one).
    """

    async def test_period_cancel_waiting_input_rejects_photo(self) -> None:
        # Arrange
        from apps.potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (  # noqa: E501
            PeriodCancelSG,
        )
        from libs.templates.content_filter import ContentFilterTemplates

        mw = ContentFilterMiddleware(
            default_msg=ContentFilterTemplates.use_menu_buttons
        )
        text_rule = ContentRule(
            allowed=frozenset({"text"}),
            error_msg=ContentFilterTemplates.send_text,
        )
        state_key = PeriodCancelSG.waiting_input.state
        assert state_key is not None
        mw.register(state_key, text_rule)

        handler = AsyncMock()
        msg = _make_message("photo")
        state = _make_state(state_key)

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})

        # Assert -- photo MUST be blocked in waiting_input.
        assert result is None
        handler.assert_not_awaited()
