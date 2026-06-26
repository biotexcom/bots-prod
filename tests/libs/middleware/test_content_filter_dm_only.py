"""ContentFilterMiddleware is a DM/FSM-flow concept.

Group surfaces (the lab board) own their own guard (TopicGroupGuard); the
content filter must pass their messages through untouched, never block them.
"""

from unittest.mock import AsyncMock, MagicMock

from aiogram.types import Message

from libs.middleware.dialog.content_filter import ContentFilterMiddleware
from libs.templates.content_filter import ContentFilterTemplates


async def test_group_message_passes_through_untouched() -> None:
    mw = ContentFilterMiddleware(default_msg=ContentFilterTemplates.use_menu_buttons)
    handler = AsyncMock(return_value="handled")
    event = MagicMock(spec=Message)
    event.content_type = "text"
    event.text = "hello"
    event.caption = None
    event.chat = MagicMock(type="supergroup")
    result = await mw(handler, event, {"state": AsyncMock()})
    handler.assert_awaited_once()  # NOT blocked
    assert result == "handled"


async def test_private_message_with_no_state_is_blocked() -> None:
    """Private-chat behaviour is unchanged: state=None → block (no handler call)."""
    mw = ContentFilterMiddleware(default_msg=ContentFilterTemplates.use_menu_buttons)
    handler = AsyncMock(return_value="handled")
    state = AsyncMock()
    state.get_state.return_value = None
    event = MagicMock(spec=Message)
    event.content_type = "text"
    event.text = "hello"
    event.caption = None
    event.chat = MagicMock(type="private")
    event.from_user = MagicMock(id=42)
    event.bot = AsyncMock()
    event.message_id = 7
    event.answer = AsyncMock(return_value=MagicMock(message_id=8))
    result = await mw(handler, event, {"state": state})
    handler.assert_not_awaited()
    assert result is None
