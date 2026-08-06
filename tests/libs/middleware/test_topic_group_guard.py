import asyncio
from collections.abc import Awaitable, Callable
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.types import CallbackQuery, Message

from libs.core.i18n import _lang_var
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
    msg.message_id = 555
    msg.delete = AsyncMock()
    msg.answer = AsyncMock(return_value=MagicMock(message_id=999))
    msg.bot = AsyncMock()
    return msg


async def test_other_chat_passes_through_untouched() -> None:
    # CRITICAL: the guard is an OUTER middleware running before LabGroupFilter.
    # An update from a DIFFERENT chat (a DM, another group) that merely reaches
    # this router must pass straight through — never a spurious "no access" toast,
    # even when is_allowed would say False. Guards the cross-surface denial bug.
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    cb = _callback()
    cb.message.chat.id = 424242  # a private/other chat, NOT the lab group
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, cb, {})
    assert result == "ok"
    cb.answer.assert_not_called()  # no wrong-surface toast
    handler.assert_awaited_once()


async def test_other_chat_message_passes_through_untouched() -> None:
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message()
    msg.chat.id = 424242  # a DM / other group
    msg.message_thread_id = None
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, msg, {})
    assert result == "ok"
    msg.delete.assert_not_awaited()  # never deletes a foreign chat's message
    handler.assert_awaited_once()


async def test_denied_button_toasts_and_stops() -> None:
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    cb = _callback()
    handler = AsyncMock()
    await guard(handler, cb, {})
    cb.answer.assert_awaited_once()
    handler.assert_not_called()  # stopped


async def test_allowed_button_passes_through() -> None:
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    cb = _callback()
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, cb, {})
    assert result == "ok"


async def test_text_in_board_topic_deleted_for_outsider() -> None:
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message()
    msg.message_thread_id = 2  # the board topic
    handler = AsyncMock()
    with patch(
        "libs.middleware.feature.topic_group_guard.schedule_delete"
    ) as scheduled:
        await guard(handler, msg, {})
    # lab-one §4.7: junk removed — scheduled with the hint, not deleted instantly.
    scheduled.assert_called_once()
    assert 555 in scheduled.call_args.args[2]
    handler.assert_not_called()


async def test_allowed_user_in_personal_topic_passes_through() -> None:
    # The core "let real work through" path: an allowed operator in a non-board
    # topic reaches the handler.
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message()
    msg.message_thread_id = 99  # a personal topic, not the board
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, msg, {})
    assert result == "ok"
    msg.delete.assert_not_awaited()


async def test_an_operators_text_on_the_board_is_deleted_and_pointed_home() -> None:
    # fix-3 §4.19 (item t): General carries board CARDS and nothing else. Even
    # an allowed operator's text is deleted — with the hint that names where it
    # belongs, her topic — instead of falling through to a general dialog.
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message()
    msg.message_thread_id = 2  # the board/General thread
    handler = AsyncMock(return_value="ok")

    result = await guard(handler, msg, {})

    assert result is None
    # lab-one §4.7: the hint posts FIRST and the human's own message rides the
    # SAME schedule_delete — no instant delete under the writer's eyes.
    msg.delete.assert_not_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_writing_here())
    handler.assert_not_called()


async def test_an_outsiders_text_on_the_board_still_says_no_access() -> None:
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message()
    msg.message_thread_id = 2
    handler = AsyncMock()

    await guard(handler, msg, {})

    msg.delete.assert_not_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_access())
    handler.assert_not_called()


def _media_message() -> AsyncMock:
    msg = _message(content_type="photo")
    msg.text = None
    msg.photo = [MagicMock()]
    msg.document = None
    msg.video = None
    msg.message_thread_id = 2  # the board/General thread
    return msg


async def test_media_on_the_board_is_deleted_like_everything_else() -> None:
    # The lab General file path is gone with its input (fix-3 §4.19): files are
    # eaten in the girl's topic, where the sorter lives.
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _media_message()
    handler = AsyncMock()

    await guard(handler, msg, {})

    msg.delete.assert_not_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_writing_here())
    handler.assert_not_called()


async def test_denied_user_in_personal_topic_deleted_with_no_access() -> None:
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message()
    msg.message_thread_id = 99  # non-board topic
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_not_awaited()
    msg.answer.assert_awaited_once_with(TopicGroupTemplates.no_access())
    handler.assert_not_called()


async def test_bot_service_message_is_ignored() -> None:
    # forum_topic_created arrives authored by OUR bot on every topic creation:
    # silently ignored — not deleted (undeletable service line), no hint, never
    # passed to handlers.
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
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
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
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
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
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
        if e["event"] == "group_service_delete_forbidden" and e["log_level"] == "error"
    ]
    assert len(errors) == 1


async def test_foreign_bot_photo_is_ignored_not_intaken() -> None:
    # Bot API 10.0: bots can see certain other bots' group messages — a foreign
    # bot's photo must NOT reach handlers (paid intake).
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message(is_bot=True, content_type="photo")
    msg.message_thread_id = 99  # a personal (girl) topic
    handler = AsyncMock()
    result = await guard(handler, msg, {})
    assert result is None
    handler.assert_not_awaited()


async def test_human_junk_text_still_deleted() -> None:
    # regression: the existing delete+hint path must survive
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message(is_bot=False, content_type="text")
    msg.message_thread_id = 2  # the board topic
    handler = AsyncMock()
    await guard(handler, msg, {})
    # lab-one §4.7: the delete is scheduled with the hint, not immediate.
    msg.delete.assert_not_awaited()


async def test_both_messages_ride_one_schedule_delete() -> None:
    # lab-one §4.7: the human's message and the hint die TOGETHER after the
    # shared 3 s (the DM content-filter pattern). A routine delete failure is
    # swallowed inside schedule_delete, which is fire-and-forget and
    # error-suppressed — the guard itself never calls msg.delete() any more.
    guard = TopicGroupGuard(
        _allow(False), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    msg = _message()
    msg.message_thread_id = 2
    handler = AsyncMock()
    with patch(
        "libs.middleware.feature.topic_group_guard.schedule_delete"
    ) as scheduled:
        await guard(handler, msg, {})  # must not raise
    msg.answer.assert_awaited_once()  # hint still posted
    scheduled.assert_called_once()
    assert scheduled.call_args.args[2] == [555, 999]
    handler.assert_not_called()


async def test_each_writer_sees_the_hint_in_their_own_language() -> None:
    """lab-one §4.7 belt (a): the hint rides `_t()` under LangMiddleware's
    per-writer contextvar, yet the owner OBSERVED a wrong language live. This
    pins the mechanism; the LIVE check is a separate acceptance step that code
    cannot close."""
    guard = TopicGroupGuard(
        _allow(True), group_id=-100500, board_topic_id=2, general_is_cards_only=True
    )
    seen: dict[str, str] = {}
    for lang, expected in (
        ("ru", "🔴 Здесь писать запрещено"),
        ("uz", "🔴 Bu yerda yozish taqiqlanadi"),
    ):
        _lang_var.set(lang)
        msg = _message()
        msg.message_thread_id = 2
        with patch("libs.middleware.feature.topic_group_guard.schedule_delete"):
            await guard(AsyncMock(), msg, {})
        seen[lang] = msg.answer.await_args.args[0]
        assert seen[lang] == expected
    _lang_var.set("ru")
    assert seen["ru"] != seen["uz"]
