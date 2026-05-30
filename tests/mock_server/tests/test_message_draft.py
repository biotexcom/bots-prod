"""sendMessageDraft (Bot API 9.5+) mock-server support.

Drafts are streaming previews keyed by ``(chat_id, draft_id)``: they return
``True``, never enter the conversation history, and overwrite their visible
frame when re-sent with the same ``draft_id``. The blank-frame case is what
the CLI translation flow relies on to hide the waiting animation.
"""

from __future__ import annotations

import pytest
from aiogram.exceptions import TelegramBadRequest

from tests.mock_server import MockBot

_CHAT = 123
_ZERO_WIDTH = "​"


@pytest.mark.asyncio
async def test_send_message_draft_returns_true_and_is_tracked() -> None:
    async with MockBot() as mock:
        ok = await mock.bot.send_message_draft(
            chat_id=_CHAT, draft_id=555, text="🔧 Настраиваю ответ."
        )
        assert ok is True
        tracked = mock.tracker.get_requests_by_method("sendMessageDraft")
        assert len(tracked) == 1
        assert int(tracked[0].data["draft_id"]) == 555


@pytest.mark.asyncio
async def test_draft_does_not_enter_conversation() -> None:
    """A draft is a preview — it must NOT appear as a real chat message."""
    async with MockBot() as mock:
        await mock.bot.send_message_draft(chat_id=_CHAT, draft_id=1, text="preview")
        assert mock.chat_state.get_conversation(_CHAT) == []
        drafts = mock.chat_state.get_drafts(_CHAT)
        assert len(drafts) == 1
        assert drafts[0].text == "preview"


@pytest.mark.asyncio
async def test_repeated_draft_same_id_overwrites_frame() -> None:
    async with MockBot() as mock:
        await mock.bot.send_message_draft(chat_id=_CHAT, draft_id=7, text="Setting")
        await mock.bot.send_message_draft(chat_id=_CHAT, draft_id=7, text="Setting...")
        drafts = mock.chat_state.get_drafts(_CHAT)
        assert len(drafts) == 1  # same draft_id → single slot
        assert drafts[0].text == "Setting..."
        assert drafts[0].update_count == 2


@pytest.mark.asyncio
async def test_blank_frame_replaces_visible_text() -> None:
    """The fix's core move: blanking the animation frame with a zero-width char."""
    async with MockBot() as mock:
        await mock.bot.send_message_draft(
            chat_id=_CHAT, draft_id=9, text="🔧 Настраиваю ответ."
        )
        await mock.bot.send_message_draft(chat_id=_CHAT, draft_id=9, text=_ZERO_WIDTH)
        draft = mock.chat_state.get_draft(_CHAT, 9)
        assert draft is not None
        assert draft.text == _ZERO_WIDTH
        assert "Настраиваю" not in (draft.text or "")


@pytest.mark.asyncio
async def test_distinct_draft_ids_are_independent() -> None:
    async with MockBot() as mock:
        await mock.bot.send_message_draft(chat_id=_CHAT, draft_id=10, text="first")
        await mock.bot.send_message_draft(chat_id=_CHAT, draft_id=20, text="second")
        assert mock.chat_state.get_draft(_CHAT, 10).text == "first"  # type: ignore[union-attr]
        assert mock.chat_state.get_draft(_CHAT, 20).text == "second"  # type: ignore[union-attr]
        assert len(mock.chat_state.get_drafts(_CHAT)) == 2


@pytest.mark.asyncio
async def test_draft_text_too_long_is_rejected() -> None:
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest):
            await mock.bot.send_message_draft(
                chat_id=_CHAT, draft_id=1, text="x" * 4097
            )
        assert mock.chat_state.get_drafts(_CHAT) == []  # rejected before state write


@pytest.mark.asyncio
async def test_draft_invalid_html_is_rejected() -> None:
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest):
            await mock.bot.send_message_draft(
                chat_id=_CHAT, draft_id=1, text="<foo>oops</foo>", parse_mode="HTML"
            )
        assert mock.chat_state.get_drafts(_CHAT) == []


@pytest.mark.asyncio
async def test_clear_resets_drafts() -> None:
    async with MockBot() as mock:
        await mock.bot.send_message_draft(chat_id=_CHAT, draft_id=1, text="hi")
        mock.clear()
        assert mock.chat_state.get_drafts(_CHAT) == []
