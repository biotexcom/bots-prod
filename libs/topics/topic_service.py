"""Forum-topic lifecycle engine (design §3.4 / §7.1, reuse §0b). ONE generic
engine: lab now, doctor later, future groups. DB is the source of truth; the
Telegram topic is a disposable rendering rebuilt 1:1 from `file_id` on demand.

MED0 builds + isolation-tests the engine against the mock server; NO real group
is wired (LAB1). Persistence of topic state is via injected ports (the Redis
thread cache here + the `OverdueTopicSource` Protocol for the sweep, Task 13) so
the asyncpg-backed adapter lands with the lab project — no cross-project import.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Literal, Protocol

import structlog
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from redis.asyncio import Redis

from libs.templates.topic_group import TopicGroupTemplates

if TYPE_CHECKING:
    from aiogram.types import ForumTopic, InlineKeyboardMarkup, Message

logger = structlog.get_logger(__name__)

# "thread not found" substrings (telegram-features error matrix) → already-deleted.
_THREAD_GONE = ("thread not found", "message thread not found", "THREAD_NOT_FOUND")

# Telegram's built-in General forum topic is always message_thread_id 1. Item 13
# renames it to the board name and hosts the board + girl-less general questions
# there, so the lab's "is this the board thread" checks compare against this.
GENERAL_THREAD_ID = 1

# Race-loss poll: when the SET NX lock is lost, wait for the winner's cache write
# (a create_forum_topic round-trip is ~hundreds of ms) before creating ourselves.
# 5 × 0.2s = 1s, well within the default 10s lock TTL.
_RACE_POLL_ATTEMPTS = 5
_RACE_POLL_INTERVAL = 0.2


class GroupApi(Protocol):
    """The bot-shaped transport subset TopicService drives. Satisfied by BOTH
    aiogram `Bot` (direct — tests, non-flood surfaces) and
    `libs.telegram.group_sender.GroupSender` (paced — lab, doctor). Topic
    creation/rebuild are group actions on the same 20/min budget (design §4.1),
    so the lab provider passes the sender here."""

    async def create_forum_topic(
        self,
        chat_id: int,
        name: str,
        *,
        icon_color: int | None = None,
        icon_custom_emoji_id: str | None = None,
    ) -> ForumTopic: ...

    async def delete_forum_topic(
        self, chat_id: int, message_thread_id: int
    ) -> bool | None: ...

    async def hide_general_forum_topic(self, chat_id: int) -> bool | None: ...

    async def edit_general_forum_topic(
        self, chat_id: int, name: str
    ) -> bool | None: ...

    async def send_message(
        self,
        chat_id: int,
        *,
        message_thread_id: int,
        text: str,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> Message: ...

    async def send_photo(
        self,
        chat_id: int,
        photo: str,
        *,
        message_thread_id: int,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> Message: ...

    async def send_video(
        self,
        chat_id: int,
        video: str,
        *,
        message_thread_id: int,
        caption: str | None = None,
        parse_mode: str | None = None,
    ) -> Message: ...

    async def send_document(
        self,
        chat_id: int,
        document: str,
        *,
        message_thread_id: int,
        caption: str | None = None,
        parse_mode: str | None = None,
    ) -> Message: ...


@dataclass(frozen=True, slots=True)
class FileRef:
    file_id: str
    kind: Literal["document", "photo", "video"]
    caption: str


@dataclass(frozen=True, slots=True)
class OverdueTopic:
    group_id: int
    thread_id: int
    key: str
    # caller already applied round-open / unanswered-question / 12h gating
    is_deletable: bool


class OverdueTopicSource(Protocol):
    """The DB-fallback sweep source (design §3.4). LAB1 supplies the asyncpg
    adapter; MED0 tests with an in-memory fake. DB is the truth, Redis only
    accelerates."""

    async def overdue(self, now: datetime) -> list[OverdueTopic]: ...


def is_thread_gone(exc: TelegramAPIError) -> bool:
    """Shared thread-gone matcher — TopicService internals + the lab deliver
    rebuild path (fix-3 §4.6) both classify a 'message thread not found' 400."""
    msg = (exc.message or "").lower()
    return any(s.lower() in msg for s in _THREAD_GONE)


class TopicService:
    __slots__ = ("_bot", "_lock_ttl", "_redis")

    def __init__(self, bot: GroupApi, redis: Redis, *, lock_ttl: int = 10) -> None:
        self._bot = bot
        self._redis = redis
        self._lock_ttl = lock_ttl

    @staticmethod
    def _thread_key(group_id: int, key: str) -> str:
        return f"topic:thread:{group_id}:{key}"

    @staticmethod
    def _lock_key(group_id: int, key: str) -> str:
        return f"topic:lock:{group_id}:{key}"

    async def bootstrap_board(self, *, group_id: int, board_name: str) -> int:
        """Rename the built-in General topic to the board name (item 13) and return
        its thread id (GENERAL_THREAD_ID). The board + the girl-less general
        questions both live in this one main topic — reverses the old «hide General
        + create a dedicated board topic» intent."""
        try:
            await self._bot.edit_general_forum_topic(chat_id=group_id, name=board_name)
        except TelegramBadRequest as exc:
            # Telegram 400s an edit that changes nothing (cf. the lab's
            # edit_forum_topic rename handling) — every boot after the first is
            # exactly that. A benign noop must not abort the caller's bootstrap
            # (it would skip the header re-post behind one isolation catch).
            # Both server spellings («message is not modified» / TOPIC_NOT_MODIFIED).
            low = exc.message.lower()
            if "not modified" not in low and "not_modified" not in low:
                raise
            logger.debug("board_rename_noop", group_id=group_id)
        logger.info(
            "topic_created",
            group_id=group_id,
            kind="board",
            thread_id=GENERAL_THREAD_ID,
        )
        return GENERAL_THREAD_ID

    async def ensure_personal_topic(
        self,
        *,
        group_id: int,
        key: str,
        name: str,
        icon_custom_emoji_id: str | None = None,
    ) -> int:
        cached = await self._redis.get(self._thread_key(group_id, key))
        if cached is not None:
            return int(cached)
        # Race guard (design §3.4): SET NX is a best-effort lock against a
        # concurrent create for the same key. The winner creates; a loser polls
        # the cache for the winner's write (below) rather than racing it to a
        # duplicate topic.
        got_lock = await self._redis.set(
            self._lock_key(group_id, key), "1", nx=True, ex=self._lock_ttl
        )
        if not got_lock:
            # Another caller is mid-create. Poll briefly for its cache write
            # instead of immediately creating a duplicate; only create as a
            # last resort (logged) if the winner never lands within the window.
            for _ in range(_RACE_POLL_ATTEMPTS):
                await asyncio.sleep(_RACE_POLL_INTERVAL)
                cached = await self._redis.get(self._thread_key(group_id, key))
                if cached is not None:
                    return int(cached)
            logger.warning("topic_create_race_lost", group_id=group_id, key=key)
        topic = await self._bot.create_forum_topic(
            chat_id=group_id, name=name, icon_custom_emoji_id=icon_custom_emoji_id
        )
        await self._redis.set(self._thread_key(group_id, key), topic.message_thread_id)
        logger.info(
            "topic_created",
            group_id=group_id,
            key=key,
            thread_id=topic.message_thread_id,
        )
        return topic.message_thread_id

    async def delete_topic(self, *, group_id: int, thread_id: int) -> bool:
        """True = deleted (or already gone) + caller may clear the mark.
        False = a real delete failure (kicked / lost rights) → KEEP the mark,
        retry next sweep (design §3.4 delete-fail handling).

        Catches the full edit/delete suppression set (handlers.md §18): a kicked
        bot raises TelegramForbiddenError, NOT TelegramBadRequest — without it
        that 403 would propagate out of `sweep` and starve every later group's
        cleanup."""
        try:
            await self._bot.delete_forum_topic(
                chat_id=group_id, message_thread_id=thread_id
            )
        except (TelegramBadRequest, TelegramForbiddenError, TelegramNotFound) as exc:
            if is_thread_gone(exc):
                logger.info(
                    "topic_deleted",
                    group_id=group_id,
                    thread_id=thread_id,
                    already_gone=True,
                )
                return True
            logger.error(
                "topic_delete_failed",
                group_id=group_id,
                thread_id=thread_id,
                error=exc.message,
            )
            return False
        logger.info(
            "topic_deleted", group_id=group_id, thread_id=thread_id, already_gone=False
        )
        return True

    async def rebuild_from_files(
        self, *, group_id: int, thread_id: int, files: list[FileRef]
    ) -> None:
        """Re-post each file by `file_id`. A stale id → a
        `TopicGroupTemplates.file_unavailable()` placeholder + log; never crash
        the rebuild (design §3.4)."""
        for ref in files:
            try:
                await self._send_one(group_id, thread_id, ref)
            except TelegramBadRequest as exc:
                logger.warning(
                    "topic_restore_file_unavailable",
                    group_id=group_id,
                    thread_id=thread_id,
                    file_kind=ref.kind,
                    error=exc.message,
                )
                await self._bot.send_message(
                    chat_id=group_id,
                    message_thread_id=thread_id,
                    text=TopicGroupTemplates.file_unavailable(),
                )
        logger.info(
            "topic_restored", group_id=group_id, thread_id=thread_id, files=len(files)
        )

    async def arm_delete_timer(self, *, group_id: int, key: str, seconds: int) -> None:
        """Redis fast-path marker (design §3.4). The sweep is the DB-fallback +
        startup safety net, so a lost Redis key never litters the group."""
        await self._redis.set(f"topic:dueat:{group_id}:{key}", "1", ex=seconds)

    async def sweep(
        self,
        source: OverdueTopicSource,
        *,
        now: datetime,
        on_deleted: Callable[[OverdueTopic], Awaitable[None]] | None = None,
    ) -> int:
        """Delete every overdue + deletable topic; clear its thread cache. A
        non-deletable topic (round open / unanswered question) is skipped. A
        topic whose delete FAILED keeps its mark for the next sweep.

        `on_deleted` (optional) is the DB write-port: invoked once per successful
        delete + cache-clear so the surface can persist the deletion (NULL the
        thread + append an event) and the next sweep cannot re-find the topic.

        Each topic is isolated: a failure in the delete, the Redis cache-clear, or
        the `on_deleted` write-back logs and skips that one item, never aborting the
        remaining overdue topics in the run (a broad except is correct at this
        per-item batch boundary). A skipped item is retried on the next sweep.
        """
        deleted = 0
        for item in await source.overdue(now):
            if not item.is_deletable:
                continue
            try:
                ok = await self.delete_topic(
                    group_id=item.group_id, thread_id=item.thread_id
                )
                if ok:
                    await self.forget_thread(group_id=item.group_id, key=item.key)
                    if on_deleted is not None:
                        await on_deleted(item)
                    deleted += 1
            except Exception:
                logger.exception(
                    "topic_sweep_item_failed", group_id=item.group_id, key=item.key
                )
        logger.info("topic_sweep_run", deleted=deleted, now=now.isoformat())
        return deleted

    async def forget_thread(self, *, group_id: int, key: str) -> None:
        """Clear the Redis thread cache for a key (after a delete / sweep)."""
        await self._redis.delete(self._thread_key(group_id, key))

    async def _send_one(self, group_id: int, thread_id: int, ref: FileRef) -> None:
        if ref.kind == "photo":
            await self._bot.send_photo(
                chat_id=group_id,
                message_thread_id=thread_id,
                caption=ref.caption,
                photo=ref.file_id,
            )
        elif ref.kind == "video":
            await self._bot.send_video(
                chat_id=group_id,
                message_thread_id=thread_id,
                caption=ref.caption,
                video=ref.file_id,
            )
        else:
            await self._bot.send_document(
                chat_id=group_id,
                message_thread_id=thread_id,
                caption=ref.caption,
                document=ref.file_id,
            )
