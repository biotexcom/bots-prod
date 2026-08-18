"""SERVICE_CONTENT_TYPES — one shared list for both group/DM middlewares."""

from aiogram.enums import ContentType

from libs.telegram.service_messages import (
    DELETABLE_SERVICE_TYPES,
    KEPT_SERVICE_TYPES,
    SERVICE_CONTENT_TYPES,
    UNDELETABLE_SERVICE_TYPES,
)


def test_covers_forum_and_chat_service_types() -> None:
    expected = {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.FORUM_TOPIC_EDITED,
        ContentType.FORUM_TOPIC_CLOSED,
        ContentType.FORUM_TOPIC_REOPENED,
        ContentType.GENERAL_FORUM_TOPIC_HIDDEN,
        ContentType.GENERAL_FORUM_TOPIC_UNHIDDEN,
        ContentType.PINNED_MESSAGE,
        ContentType.NEW_CHAT_MEMBERS,
        ContentType.LEFT_CHAT_MEMBER,
        ContentType.MESSAGE_AUTO_DELETE_TIMER_CHANGED,
        ContentType.DELETE_CHAT_PHOTO,
        ContentType.NEW_CHAT_PHOTO,
        ContentType.NEW_CHAT_TITLE,
        ContentType.CHAT_OWNER_CHANGED,
        ContentType.CHAT_OWNER_LEFT,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
        ContentType.BOOST_ADDED,
        ContentType.CHAT_BACKGROUND_SET,
        ContentType.VIDEO_CHAT_SCHEDULED,
        ContentType.VIDEO_CHAT_STARTED,
        ContentType.VIDEO_CHAT_ENDED,
        ContentType.VIDEO_CHAT_PARTICIPANTS_INVITED,
    }
    assert {ContentType(v) for v in SERVICE_CONTENT_TYPES} == expected


def test_is_a_frozenset_of_plain_values() -> None:
    # Message.content_type returns the str value — membership must work on str.
    assert isinstance(SERVICE_CONTENT_TYPES, frozenset)
    assert "pinned_message" in SERVICE_CONTENT_TYPES


def test_deletable_set_covers_the_f2_61_classes() -> None:
    # Ledger F2-61: вход/выход, смена владельца, названия/фото, закреп, таймер,
    # фон, буст, темы (closed/reopened/hidden — edited is KEPT since
    # 2026-08-18, see `KEPT_SERVICE_TYPES`), видеозвонки — все виды.
    extra = {
        ContentType.NEW_CHAT_TITLE,
        ContentType.CHAT_OWNER_CHANGED,
        ContentType.CHAT_OWNER_LEFT,
        ContentType.BOOST_ADDED,
        ContentType.CHAT_BACKGROUND_SET,
        ContentType.VIDEO_CHAT_SCHEDULED,
        ContentType.VIDEO_CHAT_STARTED,
        ContentType.VIDEO_CHAT_ENDED,
        ContentType.VIDEO_CHAT_PARTICIPANTS_INVITED,
    }
    assert extra <= DELETABLE_SERVICE_TYPES
    assert ContentType.PINNED_MESSAGE in DELETABLE_SERVICE_TYPES


def test_undeletable_set_is_exactly_the_api_permanent_plaques() -> None:
    # Bot API: topic/chat creation service messages can't be deleted by anyone.
    assert {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
    } == UNDELETABLE_SERVICE_TYPES
    assert not (UNDELETABLE_SERVICE_TYPES & DELETABLE_SERVICE_TYPES)
    assert (
        DELETABLE_SERVICE_TYPES | UNDELETABLE_SERVICE_TYPES | KEPT_SERVICE_TYPES
        == SERVICE_CONTENT_TYPES
    )


def test_the_rename_plaque_is_kept_never_deleted() -> None:
    # Owner 2026-08-18: clients repaint a topic's title FROM the «topic name
    # edited» plaque and Bot API has no silent rename — deleting it raced
    # delivery and open clients kept stale titles on every verdict recolor.
    # The plaque stays; the guard silently ignores it.
    assert {ContentType.FORUM_TOPIC_EDITED} == KEPT_SERVICE_TYPES
    assert ContentType.FORUM_TOPIC_EDITED not in DELETABLE_SERVICE_TYPES
    assert ContentType.FORUM_TOPIC_EDITED in SERVICE_CONTENT_TYPES


# --- the F2-61 delete task (post-work 2026-07-25 hardening) ---------------


async def _drain(task_name_prefix: str = "service-delete") -> None:
    import asyncio

    tasks = [
        t
        for t in asyncio.all_tasks()
        if t.get_name().startswith(task_name_prefix) and t is not asyncio.current_task()
    ]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


async def test_success_logs_deleted_with_content_type() -> None:
    # The registered fact-event fires from the TASK on actual success — never
    # at spawn time (the old spawn-site INFO was a false-success claim).
    from unittest.mock import AsyncMock

    import structlog.testing

    from libs.telegram.service_messages import spawn_service_delete

    bot = AsyncMock()
    with structlog.testing.capture_logs() as logs:
        spawn_service_delete(bot, -100, 7, "pinned_message")
        await _drain()
    bot.delete_message.assert_awaited_once_with(chat_id=-100, message_id=7)
    assert any(
        e["event"] == "group_service_message_deleted"
        and e["content_type"] == "pinned_message"
        for e in logs
    )


async def test_retry_after_sleeps_and_retries_once() -> None:
    from unittest.mock import AsyncMock, patch

    from aiogram.exceptions import TelegramRetryAfter

    from libs.telegram import service_messages

    bot = AsyncMock()
    retry = TelegramRetryAfter(method=AsyncMock(), message="flood", retry_after=7)
    bot.delete_message.side_effect = [retry, None]
    with patch.object(service_messages.asyncio, "sleep", AsyncMock()) as slept:
        await service_messages._delete_service_message(bot, -100, 7, "pinned_message")
    slept.assert_awaited_once_with(7)
    assert bot.delete_message.await_count == 2


async def test_retry_after_then_bad_request_is_suppressed() -> None:
    from unittest.mock import AsyncMock, MagicMock, patch

    import structlog.testing
    from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

    from libs.telegram import service_messages

    bot = AsyncMock()
    bot.delete_message.side_effect = [
        TelegramRetryAfter(method=AsyncMock(), message="flood", retry_after=1),
        TelegramBadRequest(method=MagicMock(), message="message to delete not found"),
    ]
    with (
        patch.object(service_messages.asyncio, "sleep", AsyncMock()),
        structlog.testing.capture_logs() as logs,
    ):
        await service_messages._delete_service_message(bot, -100, 7, "pinned_message")
    assert any(e["event"] == "group_service_delete_suppressed" for e in logs)
    assert not any(e["event"] == "group_service_message_deleted" for e in logs)


async def test_escaped_failure_pages_via_done_callback() -> None:
    # error-handling.md §7: an exception outside the absorbed set (network /
    # server class) must reach the error topic via the done-callback, never
    # die silently with the task.
    from unittest.mock import AsyncMock

    import structlog.testing
    from aiogram.exceptions import TelegramNetworkError

    from libs.telegram.service_messages import spawn_service_delete

    bot = AsyncMock()
    bot.delete_message.side_effect = TelegramNetworkError(
        method=AsyncMock(), message="boom"
    )
    with structlog.testing.capture_logs() as logs:
        spawn_service_delete(bot, -100, 7, "pinned_message")
        await _drain()
    assert any(
        e["event"] == "group_service_delete_task_failed" and e["log_level"] == "error"
        for e in logs
    )
