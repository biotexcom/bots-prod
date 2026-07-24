import asyncio
from collections.abc import Awaitable, Callable
from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.templates.topic_group import TopicGroupTemplates


def _allow(result: bool) -> Callable[[int, int], Awaitable[bool]]:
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


def _message(*, is_bot: bool = False, content_type: str = "text") -> AsyncMock:
    msg = AsyncMock(spec=Message)
    msg.chat = MagicMock()
    msg.chat.id = -100500
    msg.from_user = MagicMock()
    msg.from_user.id = 77
    msg.from_user.is_bot = is_bot
    msg.content_type = content_type
    msg.text = "junk"
    msg.delete = AsyncMock()
    msg.answer = AsyncMock(return_value=MagicMock(message_id=999))
    msg.bot = AsyncMock()
    return msg


async def test_other_chat_passes_through_untouched() -> None:
    # CRITICAL: the guard is an OUTER middleware running before LabGroupFilter.
    # An update from a DIFFERENT chat (a DM, another group) that merely reaches
    # this router must pass straight through — never a spurious "no access" toast,
    # even when is_allowed would say False. Guards the cross-surface denial bug.
    guard = TopicGroupGuard(_allow(False), group_id=-100500, board_topic_id=2)
    cb = _callback()
    cb.message.chat.id = 424242  # a private/other chat, NOT the lab group
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, cb, {})
    assert result == "ok"
    cb.answer.assert_not_called()  # no wrong-surface toast
    handler.assert_awaited_once()


async def test_other_chat_message_passes_through_untouched() -> None:
    guard = TopicGroupGuard(_allow(False), group_id=-100500, board_topic_id=2)
    msg = _message()
    msg.chat.id = 424242  # a DM / other group
    msg.message_thread_id = None
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, msg, {})
    assert result == "ok"
    msg.delete.assert_not_awaited()  # never deletes a foreign chat's message
    handler.assert_awaited_once()


async def test_denied_button_toasts_and_stops() -> None:
    guard = TopicGroupGuard(_allow(False), group_id=-100500, board_topic_id=2)
    cb = _callback()
    handler = AsyncMock()
    await guard(handler, cb, {})
    cb.answer.assert_awaited_once()
    handler.assert_not_called()  # stopped


async def test_allowed_button_passes_through() -> None:
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    cb = _callback()
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, cb, {})
    assert result == "ok"


async def test_text_in_board_topic_deleted_for_outsider() -> None:
    guard = TopicGroupGuard(_allow(False), group_id=-100500, board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 2  # the board topic
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()  # junk removed
    handler.assert_not_called()


async def test_allowed_user_in_personal_topic_passes_through() -> None:
    # The core "let real work through" path: an allowed operator in a non-board
    # topic reaches the handler.
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 99  # a personal topic, not the board
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, msg, {})
    assert result == "ok"
    msg.delete.assert_not_awaited()


async def test_allowed_text_on_board_thread_passes_to_dialog() -> None:
    # item 13/15: the board/General thread also hosts girl-less general Q&A — an
    # allowed operator's TEXT falls through to the handler (dialog), NOT deleted.
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 2  # the board/General thread
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, msg, {})
    assert result == "ok"
    msg.delete.assert_not_awaited()


async def test_file_on_board_thread_deleted_with_use_buttons_hint() -> None:
    # A stray FILE on the board/General thread is rejected (cards only, C9) — with
    # the softer "use the buttons" hint, NOT "no access".
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    msg = _message(content_type="document")
    msg.text = None  # a file (no text) — not general Q&A
    msg.message_thread_id = 2
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.use_buttons())
    handler.assert_not_called()


def _media_message() -> AsyncMock:
    msg = _message(content_type="photo")
    msg.text = None
    msg.photo = [MagicMock()]
    msg.document = None
    msg.video = None
    msg.message_thread_id = 2  # the board/General thread
    return msg


async def test_media_on_board_thread_passes_when_files_allowed() -> None:
    # f8c row 30: with board_files_pass=True an ALLOWED operator's media on the
    # board/General thread reaches the handler (the lab General file path).
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, board_files_pass=True
    )
    msg = _media_message()
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, msg, {})
    assert result == "ok"
    msg.delete.assert_not_awaited()
    handler.assert_awaited_once()


async def test_media_on_board_thread_deleted_for_non_operator_even_with_pass() -> None:
    # The files-pass is only for ALLOWED operators — a non-operator's media is still
    # deleted (the access gate is untouched).
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, board_files_pass=True
    )
    msg = _media_message()
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()
    handler.assert_not_called()


async def test_denied_user_in_personal_topic_deleted_with_no_access() -> None:
    guard = TopicGroupGuard(_allow(False), group_id=-100500, board_topic_id=2)
    msg = _message()
    msg.message_thread_id = 99  # non-board topic
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_access())
    handler.assert_not_called()


async def test_bot_service_message_is_ignored() -> None:
    # forum_topic_created arrives authored by OUR bot on every topic creation:
    # silently ignored — not deleted (undeletable service line), no hint, never
    # passed to handlers.
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    msg = _message(is_bot=True, content_type="forum_topic_created")
    msg.message_thread_id = 2  # the board topic
    handler = AsyncMock()
    result = await guard(handler, msg, {})
    assert result is None
    handler.assert_not_awaited()  # NOT passed through
    msg.delete.assert_not_awaited()  # no delete attempt
    msg.answer.assert_not_awaited()  # no «нет доступа» hint


async def _drain_service_deletes() -> None:
    from libs.telegram import service_messages

    await asyncio.gather(*service_messages._SERVICE_DELETE_TASKS)


async def test_deletable_service_plaque_is_deleted_immediately() -> None:
    # F2-61 (RED against today: the guard only logs group_message_ignored — a
    # deletable service plaque should leave the group on sight).
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    msg = _message(is_bot=True, content_type="pinned_message")
    msg.message_id = 555
    msg.message_thread_id = 99
    handler = AsyncMock()
    result = await guard(handler, msg, {})
    await _drain_service_deletes()
    assert result is None
    msg.bot.delete_message.assert_awaited_once_with(chat_id=-100500, message_id=555)
    handler.assert_not_called()


async def test_delete_forbidden_pages_once_per_chat() -> None:
    # F2-01 one-page pattern: rights revoked → ONE error page, then silence.
    from aiogram.exceptions import TelegramForbiddenError
    from structlog.testing import capture_logs

    from libs.telegram import service_messages

    service_messages._FORBIDDEN_PAGED_CHATS.clear()
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    handler = AsyncMock()
    with capture_logs() as logs:
        for mid in (556, 557):
            msg = _message(is_bot=True, content_type="pinned_message")
            msg.message_id = mid
            msg.message_thread_id = 99
            msg.bot.delete_message.side_effect = TelegramForbiddenError(
                method=MagicMock(), message="Forbidden: not enough rights"
            )
            await guard(handler, msg, {})
            await _drain_service_deletes()
    errors = [
        e
        for e in logs
        if e["event"] == "group_service_delete_forbidden"
        and e["log_level"] == "error"
    ]
    assert len(errors) == 1


async def test_foreign_bot_photo_is_ignored_not_intaken() -> None:
    # Bot API 10.0: bots can see certain other bots' group messages — a foreign
    # bot's photo must NOT reach handlers (paid intake).
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    msg = _message(is_bot=True, content_type="photo")
    msg.message_thread_id = 99  # a personal (girl) topic
    handler = AsyncMock()
    result = await guard(handler, msg, {})
    assert result is None
    handler.assert_not_awaited()


async def test_human_junk_text_still_deleted() -> None:
    # regression: the existing delete+hint path must survive
    guard = TopicGroupGuard(_allow(False), group_id=-100500, board_topic_id=2)
    msg = _message(is_bot=False, content_type="text")
    msg.message_thread_id = 2  # the board topic
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited_once()


async def test_delete_failure_is_suppressed_and_hint_still_sent() -> None:
    # A routine delete failure (already gone / too old / lost rights) must NOT
    # propagate to the error topic — the guard swallows it and still posts the
    # self-deleting hint.
    guard = TopicGroupGuard(_allow(False), group_id=-100500, board_topic_id=2)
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
