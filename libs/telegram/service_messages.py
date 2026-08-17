"""Service-message content types + the on-sight cleanup for a working group.

ONE list (design §4.4): `TopicGroupGuard` handles these in a work group;
`ManagerAccessMiddleware` passes them through in private chats. Values mirror
aiogram's ContentType service members (verified against aiogram 3.29.1).

F2-61: a service plaque (join/leave, owner change, title/photo, pin, timer,
background, boost, topic edits, video-chat lines) is junk in a working group —
the guard deletes every DELETABLE one on sight. Only the creation plaques
(`forum_topic_created` / `*_chat_created`) are UNDELETABLE by anyone (Bot API),
so they stay.
"""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.enums import ContentType
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramRetryAfter,
)

logger = structlog.get_logger(__name__)

SERVICE_CONTENT_TYPES: frozenset[ContentType] = frozenset(
    {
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
)

# Bot API: creation plaques are permanent — deleting them 400s guaranteed.
UNDELETABLE_SERVICE_TYPES: frozenset[ContentType] = frozenset(
    {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
    }
)

DELETABLE_SERVICE_TYPES: frozenset[ContentType] = (
    SERVICE_CONTENT_TYPES - UNDELETABLE_SERVICE_TYPES
)

# F2-61: supervised fire-and-forget deletes (the handler must not sleep out a
# 429) + one error page per chat per process (F2-01 pattern).
_SERVICE_DELETE_TASKS: set[asyncio.Task[None]] = set()
_FORBIDDEN_PAGED_CHATS: set[int] = set()

# Live 2026-08-18 (the topic-recolor hunt): the «topic name edited» plaque is
# the MESSENGER — clients repaint a topic's title FROM it, and Bot API offers
# no silent rename (core.telegram.org/api/forum: the rename travels as the
# service message; verified online 2026-08-18). Clients apply the new name the
# moment the update ARRIVES — deleting the plaque afterwards does not revert
# it — so the delay only has to cover DELIVERY: 2.5s makes every client
# repaint while the plaque barely flashes. An instant delete raced delivery
# and open clients kept the stale 🔵 on every verdict recolor.
_TOPIC_EDIT_PLAQUE_DELAY_S = 2.5


def spawn_service_delete(
    bot: Bot, chat_id: int, message_id: int, content_type: str
) -> None:
    """F2-61: delete a service plaque NOW — supervised fire-and-forget. Races are
    routine (an admin bot beat us); a rights loss pages ONCE per chat; an
    exception the coroutine does not absorb (network/server class) is paged by
    the done-callback, never lost to GC (post-work 2026-07-25)."""
    task = asyncio.create_task(
        _delete_service_message(bot, chat_id, message_id, content_type),
        name=f"service-delete-{chat_id}-{message_id}",
    )
    _SERVICE_DELETE_TASKS.add(task)
    task.add_done_callback(_SERVICE_DELETE_TASKS.discard)
    task.add_done_callback(_log_service_delete_failure)


def _log_service_delete_failure(task: asyncio.Task[None]) -> None:
    """Supervision (error-handling.md §7): page an escaped delete failure."""
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error(
            "group_service_delete_task_failed", task=task.get_name(), exc_info=exc
        )


async def _delete_service_message(
    bot: Bot, chat_id: int, message_id: int, content_type: str
) -> None:
    # Callers pass either the bare value or the enum's str repr — match both.
    if ContentType.FORUM_TOPIC_EDITED.value in content_type.lower():
        # The rename messenger — let every client apply the new title first.
        await asyncio.sleep(_TOPIC_EDIT_PLAQUE_DELAY_S)
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramRetryAfter as exc:
        await asyncio.sleep(exc.retry_after)
        try:
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
        except (TelegramBadRequest, TelegramNotFound) as retry_exc:
            # An admin raced us during the flood wait — routine.
            logger.debug(
                "group_service_delete_suppressed",
                chat_id=chat_id,
                message_id=message_id,
                error=str(retry_exc),
            )
            return
    except (TelegramBadRequest, TelegramNotFound) as exc:
        # An admin raced us / plaque already gone — routine.
        logger.debug(
            "group_service_delete_suppressed",
            chat_id=chat_id,
            message_id=message_id,
            error=str(exc),
        )
        return
    except TelegramForbiddenError as exc:
        if chat_id in _FORBIDDEN_PAGED_CHATS:
            logger.debug(
                "group_service_delete_forbidden", chat_id=chat_id, error=str(exc)
            )
            return
        _FORBIDDEN_PAGED_CHATS.add(chat_id)
        # can_delete_messages was revoked — page ONCE per chat (F2-01 pattern).
        logger.error("group_service_delete_forbidden", chat_id=chat_id, error=str(exc))
        return
    # The registered fact-event fires only when the delete actually LANDED —
    # the spawn site claiming it up-front was a false-success log (post-work
    # 2026-07-25).
    logger.info(
        "group_service_message_deleted",
        chat_id=chat_id,
        message_id=message_id,
        content_type=content_type,
    )
