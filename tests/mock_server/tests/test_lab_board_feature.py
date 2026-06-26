"""Mock-feature coverage for the lab board flow.

Proves the mock server is a 100% replacement for the Telegram API surface LAB1
actually calls: posting + editing the board card, creating / navigating /
deleting a forum topic, pinning the passport, hiding General. Drives the mock
directly (no dispatcher) — the gate for the testing.md mock-parity rule.
"""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from tests.mock_server import MockTelegramBot

GROUP_ID = -1001234567890
BOARD_TOPIC_ID = 2


@pytest.fixture
async def lab_bot() -> AsyncIterator[MockTelegramBot]:
    async with MockTelegramBot(
        None,  # type: ignore[arg-type]  # no dispatcher — drive the API directly
        user_id=999,
        chat_id=GROUP_ID,
        chat_type="supergroup",
        message_thread_id=BOARD_TOPIC_ID,
    ) as bot:
        yield bot


async def test_board_card_post_and_edit(lab_bot: MockTelegramBot) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Keldi", callback_data="labc:arr:5")]
        ]
    )
    msg = await lab_bot.bot.send_photo(
        chat_id=GROUP_ID,
        message_thread_id=BOARD_TOPIC_ID,
        photo="passport",
        caption="🤰 · ⏳",
        reply_markup=kb,
    )
    assert msg.message_id

    # Both edits the board card uses must be served by the mock AND persist to
    # ChatState (so "what the operator sees" assertions hold).
    await lab_bot.bot.edit_message_caption(
        chat_id=GROUP_ID, message_id=msg.message_id, caption="🤰 · ✅ Keldi"
    )
    await lab_bot.bot.edit_message_reply_markup(
        chat_id=GROUP_ID,
        message_id=msg.message_id,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[]),
    )
    stored = lab_bot.get_message(msg.message_id)
    assert stored is not None and stored.text is not None and "Keldi" in stored.text


async def test_forum_topic_lifecycle(lab_bot: MockTelegramBot) -> None:
    await lab_bot.bot.hide_general_forum_topic(chat_id=GROUP_ID)
    topic = await lab_bot.bot.create_forum_topic(chat_id=GROUP_ID, name="✅ 🤰 12 iyun")
    thread = topic.message_thread_id

    passport = await lab_bot.bot.send_photo(
        chat_id=GROUP_ID, message_thread_id=thread, photo="passport", caption="🤰"
    )
    await lab_bot.bot.pin_chat_message(chat_id=GROUP_ID, message_id=passport.message_id)
    await lab_bot.bot.edit_forum_topic(
        chat_id=GROUP_ID, message_thread_id=thread, name="❌ 🤰 12 iyun"
    )
    await lab_bot.bot.delete_forum_topic(chat_id=GROUP_ID, message_thread_id=thread)
    # a second delete → mock raises "message thread not found" (already-gone path)
    from aiogram.exceptions import TelegramBadRequest

    with pytest.raises(TelegramBadRequest):
        await lab_bot.bot.delete_forum_topic(chat_id=GROUP_ID, message_thread_id=thread)


async def test_bot_download_photo_and_document_returns_bytes(
    lab_bot: MockTelegramBot, tmp_path: "Path"
) -> None:
    """LAB2 intake downloads photo/PDF via `bot.download` (getFile → file bytes).
    The mock must serve bytes for any file_id, not just .mp4 video paths."""
    for kind, file_id in (("photo", "photo-f1"), ("document", "doc-f1")):
        dest = tmp_path / f"{kind}.bin"
        await lab_bot.bot.download(file_id, destination=str(dest))
        assert dest.read_bytes(), f"{kind} download returned no bytes"
