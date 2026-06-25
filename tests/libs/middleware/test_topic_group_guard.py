from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.templates.topic_group import TopicGroupTemplates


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


async def test_allowed_user_in_personal_topic_passes_through():
    # The core "let real work through" path: an allowed operator in a non-board
    # topic reaches the handler.
    guard = TopicGroupGuard(_allow(True), board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 99  # a personal topic, not the board
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, msg, {})
    assert result == "ok"
    msg.delete.assert_not_awaited()


async def test_allowed_user_in_board_topic_gets_use_buttons_hint():
    # Board topic is bot-cards only → even an allowed member's text is deleted,
    # but with the softer "use the buttons" hint, NOT "no access".
    guard = TopicGroupGuard(_allow(True), board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 2  # the board
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.use_buttons())
    handler.assert_not_called()


async def test_denied_user_in_personal_topic_deleted_with_no_access():
    guard = TopicGroupGuard(_allow(False), board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 99  # non-board topic
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_access())
    handler.assert_not_called()


async def test_delete_failure_is_suppressed_and_hint_still_sent():
    # A routine delete failure (already gone / too old / lost rights) must NOT
    # propagate to the error topic — the guard swallows it and still posts the
    # self-deleting hint.
    guard = TopicGroupGuard(_allow(False), board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 2
    msg.delete = AsyncMock(
        side_effect=TelegramBadRequest(
            method=MagicMock(), message="message can't be deleted"
        )
    )
    handler = AsyncMock()
    await guard(handler, msg, {})  # must not raise
    msg.answer.assert_awaited_once()  # hint still posted
    handler.assert_not_called()
