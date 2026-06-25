"""Forum-topic lifecycle engine (design §3.4 / §7.1, reuse §0b). ONE generic
engine: lab now, doctor later, future groups. DB is the source of truth; the
Telegram topic is a disposable rendering rebuilt 1:1 from `file_id` on demand.

MED0 builds + isolation-tests the engine against the mock server; NO real group
is wired (LAB1). Persistence of topic state is via injected ports (the Redis
thread cache here + the `OverdueTopicSource` Protocol for the sweep, Task 13) so
the asyncpg-backed adapter lands with the lab project — no cross-project import.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

# "thread not found" substrings (telegram-features error matrix) → already-deleted.
_THREAD_GONE = ("thread not found", "message thread not found", "THREAD_NOT_FOUND")


@dataclass(frozen=True, slots=True)
class FileRef:
    file_id: str
    kind: str  # "document" | "photo" | "video"
    caption: str


@dataclass(frozen=True, slots=True)
class OverdueTopic:
    group_id: int
    thread_id: int
    key: str
    # caller already applied round-open / unanswered-question / 24h gating
    is_deletable: bool


class OverdueTopicSource(Protocol):
    """The DB-fallback sweep source (design §3.4). LAB1 supplies the asyncpg
    adapter; MED0 tests with an in-memory fake. DB is the truth, Redis only
    accelerates."""

    async def overdue(self, now: datetime) -> list[OverdueTopic]: ...


def _is_thread_gone(exc: TelegramBadRequest) -> bool:
    msg = (exc.message or "").lower()
    return any(s.lower() in msg for s in _THREAD_GONE)


class TopicService:
    __slots__ = ("_bot", "_lock_ttl", "_redis")

    def __init__(self, bot: Bot, redis: Redis, *, lock_ttl: int = 10) -> None:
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
        await self._bot.hide_general_forum_topic(chat_id=group_id)
        topic = await self._bot.create_forum_topic(chat_id=group_id, name=board_name)
        logger.info(
            "topic_created",
            group_id=group_id,
            kind="board",
            thread_id=topic.message_thread_id,
        )
        return topic.message_thread_id

    async def ensure_personal_topic(
        self, *, group_id: int, key: str, name: str
    ) -> int:
        cached = await self._redis.get(self._thread_key(group_id, key))
        if cached is not None:
            return int(cached)
        # Race guard (design §3.4): SET NX serializes create-vs-create/delete.
        got_lock = await self._redis.set(
            self._lock_key(group_id, key), "1", nx=True, ex=self._lock_ttl
        )
        if not got_lock:
            # someone else is creating — re-read after the lock holder finishes
            cached = await self._redis.get(self._thread_key(group_id, key))
            if cached is not None:
                return int(cached)
            logger.warning("topic_create_race_lost", group_id=group_id, key=key)
        topic = await self._bot.create_forum_topic(chat_id=group_id, name=name)
        await self._redis.set(
            self._thread_key(group_id, key), topic.message_thread_id
        )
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
        retry next sweep (design §3.4 delete-fail handling)."""
        try:
            await self._bot.delete_forum_topic(
                chat_id=group_id, message_thread_id=thread_id
            )
        except TelegramBadRequest as exc:
            if _is_thread_gone(exc):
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
        """Re-post each file by `file_id`. A stale id → "файл недоступен"
        placeholder + log; never crash the rebuild (design §3.4)."""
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
                    text="⚠️ файл недоступен / fayl mavjud emas",
                )
        logger.info(
            "topic_restored", group_id=group_id, thread_id=thread_id, files=len(files)
        )

    async def arm_delete_timer(self, *, group_id: int, key: str, seconds: int) -> None:
        """Redis fast-path marker (design §3.4). The sweep is the DB-fallback +
        startup safety net, so a lost Redis key never litters the group."""
        await self._redis.set(f"topic:dueat:{group_id}:{key}", "1", ex=seconds)

    async def sweep(self, source: OverdueTopicSource, *, now: datetime) -> int:
        """Delete every overdue + deletable topic; clear its thread cache. A
        non-deletable topic (round open / unanswered question) is skipped. A
        topic whose delete FAILED keeps its mark for the next sweep."""
        deleted = 0
        for item in await source.overdue(now):
            if not item.is_deletable:
                continue
            ok = await self.delete_topic(
                group_id=item.group_id, thread_id=item.thread_id
            )
            if ok:
                await self._redis.delete(self._thread_key(item.group_id, item.key))
                deleted += 1
        logger.info("topic_sweep_run", deleted=deleted, now=now.isoformat())
        return deleted

    async def _send_one(self, group_id: int, thread_id: int, ref: FileRef) -> None:
        common = {
            "chat_id": group_id,
            "message_thread_id": thread_id,
            "caption": ref.caption,
        }
        if ref.kind == "photo":
            await self._bot.send_photo(photo=ref.file_id, **common)
        elif ref.kind == "video":
            await self._bot.send_video(video=ref.file_id, **common)
        else:
            await self._bot.send_document(document=ref.file_id, **common)
