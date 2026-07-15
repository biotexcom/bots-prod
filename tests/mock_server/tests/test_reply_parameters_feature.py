"""ф6 T9 — mock parity: reply_parameters on sendPhoto/sendMessage is captured
as reply_to_message on the StoredMessage (the secondary-round reply chain)."""

from __future__ import annotations

from aiogram.types import ReplyParameters

from tests.mock_server import MockBot


async def test_send_photo_captures_reply_parameters() -> None:
    async with MockBot() as mock:
        await mock.bot.send_photo(
            chat_id=1,
            photo="passport-file-id",
            caption="round 2",
            reply_parameters=ReplyParameters(
                message_id=555, allow_sending_without_reply=True
            ),
        )
        last = mock.chat_state.get_last_bot_message(1)
        assert last is not None
        assert last.reply_to_message == 555


async def test_send_message_captures_reply_parameters() -> None:
    async with MockBot() as mock:
        await mock.bot.send_message(
            chat_id=1,
            text="verdict tail",
            reply_parameters=ReplyParameters(
                message_id=777, allow_sending_without_reply=True
            ),
        )
        last = mock.chat_state.get_last_bot_message(1)
        assert last is not None
        assert last.reply_to_message == 777


async def test_no_reply_parameters_is_none() -> None:
    async with MockBot() as mock:
        await mock.bot.send_photo(chat_id=1, photo="p", caption="round 1")
        last = mock.chat_state.get_last_bot_message(1)
        assert last is not None
        assert last.reply_to_message is None
