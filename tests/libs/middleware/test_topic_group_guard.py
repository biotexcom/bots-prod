from unittest.mock import AsyncMock, MagicMock

from aiogram.types import CallbackQuery, Message

from libs.middleware.feature.topic_group_guard import TopicGroupGuard


def _allow(result: bool):
    async def _is_allowed(chat_id: int, user_id: int) -> bool:
        return result

    return _is_allowed


def _callback() -> AsyncMock:
    # aiogram pydantic fields aren't exposed by spec — assign them explicitly
    # (plain spec allows SET, blocks GET of unset fields) so isinstance still holds.
    # `.answer` is an aiogram shortcut (returns a TelegramMethod, not an async
    # def), so spec makes it a sync MagicMock — force it async.
    cb = AsyncMock(spec=CallbackQuery)
    cb.message = AsyncMock()
    cb.message.chat.id = -100500
    cb.from_user = MagicMock()
    cb.from_user.id = 77
    cb.answer = AsyncMock()
    return cb


def _message() -> AsyncMock:
    msg = AsyncMock(spec=Message)
    msg.chat = MagicMock()
    msg.chat.id = -100500
    msg.from_user = MagicMock()
    msg.from_user.id = 77
    msg.text = "junk"
    msg.delete = AsyncMock()
    msg.answer = AsyncMock(return_value=MagicMock(message_id=999))
    msg.bot = AsyncMock()
    return msg


async def test_denied_button_toasts_and_stops():
    guard = TopicGroupGuard(_allow(False), board_topic_id=2)
    cb = _callback()
    handler = AsyncMock()
    await guard(handler, cb, {})
    cb.answer.assert_awaited_once()
    handler.assert_not_called()  # stopped


async def test_allowed_button_passes_through():
    guard = TopicGroupGuard(_allow(True), board_topic_id=2)
    cb = _callback()
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, cb, {})
    assert result == "ok"


async def test_text_in_board_topic_deleted_for_outsider():
    guard = TopicGroupGuard(_allow(False), board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 2  # the board topic
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()  # junk removed
    handler.assert_not_called()
