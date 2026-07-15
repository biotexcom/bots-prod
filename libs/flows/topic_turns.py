"""Per-topic line queue + debounce/FIFO conductor for group brain dialogs (ф5а §4.2).

D2 (design §2, verbatim intent): a group topic must survive MANY writers. The
buffered lines live in a **Redis LIST** — restart-safe (parent Grill 4): a crash
mid-turn loses no human line. The timers, locks and worker tasks are
**process-local BY DESIGN** — a lock must die with the process that holds it; a
Redis run-flag would add the stuck-topic failure mode a crash-released asyncio
lock cannot have. Single process / single worker is architecture-LOCKED
(`main.md`).

Peek-then-commit durability: a batch's lines are TRIMMED off the queue ONLY after
its turn posted / went silent / was dropped. A crash between the Telegram send and
the trim re-runs the batch on restart (at-least-once: a duplicated brain reply over
a never-lost human line — grill №1/№2).

Timers/locks/workers die with the process; queued lines survive in Redis and the
startup flush (`flush_pending_on_startup`) re-runs them.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

import structlog

from libs.models.enums import Surface

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

# Debounce/batch tuning (design §4.2). Module-level so tests monkeypatch them.
QUIET_WINDOW_S = 3.0
MAX_BATCH_WAIT_S = 15.0
MAX_BATCH_LINES = 20
MAX_REBUILD_STREAK = 2
# 7 days, refreshed on every write — an abandoned topic queue ages out.
QUEUE_TTL_S = 604_800

# The REBUILD preamble (§4.18-A4): the previous draft was discarded because newer
# lines arrived — the brain answers the full picture, not the reply nobody saw.
# Shared verbatim by every batch runner (doctor + lab) so the two never drift.
REBUILD_LINE = (
    "REBUILD: your previous reply was NOT delivered — new lines arrived first; "
    "answer on the full picture."
)


class TurnOutcome(StrEnum):
    """What one batch turn did — the runner's verdict to the conductor."""

    POSTED = "posted"
    SILENT = "silent"
    REBUILD = "rebuild"
    DROPPED = "dropped"


@dataclass(frozen=True, slots=True)
class TopicKey:
    """A group topic: (chat, thread). The General thread has no id → slot 0."""

    chat_id: int
    thread_id: int | None

    @property
    def slot(self) -> int:
        return self.thread_id or 0


@dataclass(frozen=True, slots=True, kw_only=True)
class TopicLine:
    """One buffered human line, JSON-round-tripped through the Redis LIST."""

    message_id: int
    from_id: int
    text: str
    surface: str
    ts: str
    reply_to_message_id: int | None = None
    reply_quote: str | None = None

    def dump(self) -> str:
        """Serialize to the JSON string stored in the Redis LIST."""
        return json.dumps(
            {
                "message_id": self.message_id,
                "from_id": self.from_id,
                "text": self.text,
                "surface": self.surface,
                "ts": self.ts,
                "reply_to_message_id": self.reply_to_message_id,
                "reply_quote": self.reply_quote,
            }
        )

    @classmethod
    def load(cls, raw: str) -> TopicLine:
        """Rebuild a line from its stored JSON string."""
        return cls(**json.loads(raw))


@dataclass(frozen=True, slots=True)
class BatchInfo:
    """The conductor's per-batch context handed to the runner."""

    waited_s: float
    rebuild_streak: int

    @property
    def force_post(self) -> bool:
        """The rebuild loop is capped — post unconditionally past the cap."""
        return self.rebuild_streak > MAX_REBUILD_STREAK


type TopicBatchRunner = Callable[
    [TopicKey, tuple[TopicLine, ...], BatchInfo], Awaitable[TurnOutcome]
]


def queue_key_for(key: TopicKey) -> str:
    """The Redis LIST key holding a topic's buffered lines."""
    return f"brain_dialog:q:{key.chat_id}:{key.slot}"


class TopicTurnQueue:
    """Redis LIST ops ONLY — the durable, restart-safe line buffer."""

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def push(self, key: TopicKey, line: TopicLine) -> int:
        """Append a line (RPUSH), refresh the TTL, return the new queue length."""
        name = queue_key_for(key)
        length = int(await self._redis.rpush(name, line.dump()))  # type: ignore[misc]
        await self._redis.expire(name, QUEUE_TTL_S)
        return length

    async def peek(self, key: TopicKey, limit: int) -> tuple[TopicLine, ...]:
        """The first `limit` buffered lines, oldest first — WITHOUT removing them."""
        raw: list[str] = await self._redis.lrange(  # type: ignore[misc]
            queue_key_for(key), 0, limit - 1
        )
        return tuple(TopicLine.load(item) for item in raw)

    async def commit(self, key: TopicKey, n: int) -> None:
        """Drop the first `n` consumed lines (peek-then-commit durability)."""
        # LTRIM keeps the inclusive [n, -1] range → drops the first n consumed.
        await self._redis.ltrim(queue_key_for(key), n, -1)  # type: ignore[misc]

    async def size(self, key: TopicKey) -> int:
        """How many lines are currently buffered for the topic."""
        return int(await self._redis.llen(queue_key_for(key)))  # type: ignore[misc]

    async def scan_pending(self) -> list[TopicKey]:
        """Every topic key with a non-empty queue (startup recovery)."""
        keys: list[TopicKey] = []
        async for name in self._redis.scan_iter(
            match="brain_dialog:q:*", count=100
        ):
            # chat ids are NEGATIVE — rsplit on the last two ':' only.
            _, chat_s, slot_s = name.rsplit(":", 2)
            slot = int(slot_s)
            keys.append(TopicKey(chat_id=int(chat_s), thread_id=slot or None))
        return keys


class TopicTurnConductor:
    """Process-local debounce timers + per-topic FIFO workers over the queue.

    Everything here dies with the process ON PURPOSE (D2) — the queue is the
    only durable state.
    """

    __slots__ = (
        "_deadline",
        "_first_at",
        "_locks",
        "_pending",
        "_queue",
        "_runners",
        "_tasks",
        "_timers",
        "_workers",
    )

    def __init__(self, queue: TopicTurnQueue) -> None:
        self._queue = queue
        self._runners: dict[str, TopicBatchRunner] = {}
        self._locks: dict[TopicKey, asyncio.Lock] = {}
        self._first_at: dict[TopicKey, float] = {}
        self._deadline: dict[TopicKey, float] = {}
        self._timers: dict[TopicKey, asyncio.Task[None]] = {}
        self._workers: dict[TopicKey, asyncio.Task[None]] = {}
        # Producer→consumer wake flag: a line landing in the worker's
        # empty-peek→exit window sets this so the worker re-drains instead of
        # stranding the line until the next submit (closes the dedup race).
        self._pending: dict[TopicKey, bool] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    @property
    def queue(self) -> TopicTurnQueue:
        return self._queue

    def register_runner(self, surface: Surface, runner: TopicBatchRunner) -> None:
        """Bind a surface's batch runner — the conductor calls it per topic."""
        self._runners[surface.value] = runner

    async def submit(
        self, key: TopicKey, line: TopicLine, *, urgent: bool = False
    ) -> None:
        """Enqueue a line and (re)arm the topic's debounce; `urgent` flushes now."""
        length = await self._queue.push(key, line)
        self._pending[key] = True
        logger.info(
            "topic_line_enqueued",
            chat_id=key.chat_id,
            thread_id=key.thread_id,
            message_id=line.message_id,
            surface=line.surface,
            urgent=urgent,
            queue_len=length,
        )
        # Arm the debounce with NO await between the check and the set — the
        # single-threaded loop makes this atomic.
        now = asyncio.get_running_loop().time()
        self._first_at.setdefault(key, now)
        self._deadline[key] = min(
            now + QUIET_WINDOW_S, self._first_at[key] + MAX_BATCH_WAIT_S
        )
        if urgent or length >= MAX_BATCH_LINES:
            waited = 0.0 if urgent else now - self._first_at[key]
            self._cancel_timer(key)
            self._first_at.pop(key, None)
            self._deadline.pop(key, None)
            self._ensure_worker(key, waited_s=waited)
        elif key not in self._timers:
            self._spawn_timer(key)

    def submit_exclusive(
        self, key: TopicKey, coro_factory: Callable[[], Awaitable[None]]
    ) -> bool:
        """Try-acquire the topic: run `coro_factory` under the topic lock when
        no worker holds it, else return False (a turn is in flight)."""
        if self._lock(key).locked():
            return False

        async def _run() -> None:
            async with self._lock(key):
                await coro_factory()

        self._spawn(_run())
        return True

    async def flush_pending_on_startup(self) -> None:
        """Re-run every topic that still has buffered lines after a restart (D2)."""
        for key in await self._queue.scan_pending():
            size = await self._queue.size(key)
            logger.info(
                "topic_queue_recovered",
                chat_id=key.chat_id,
                thread_id=key.thread_id,
                size=size,
            )
            self._pending[key] = True
            self._ensure_worker(key, waited_s=0.0)

    async def shutdown(self) -> None:
        """Cancel every timer/worker task (queued lines survive in Redis, D2)."""
        tasks = [*self._timers.values(), *self._workers.values(), *self._tasks]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    # -- internals ---------------------------------------------------------

    def _lock(self, key: TopicKey) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = self._locks[key] = asyncio.Lock()
        return lock

    def _cancel_timer(self, key: TopicKey) -> None:
        task = self._timers.pop(key, None)
        if task is not None:
            task.cancel()

    def _spawn_timer(self, key: TopicKey) -> None:
        task = asyncio.create_task(self._timer(key))
        self._timers[key] = task
        self._track(task)

    async def _timer(self, key: TopicKey) -> None:
        try:
            while True:
                deadline = self._deadline.get(key)
                if deadline is None:
                    return
                now = asyncio.get_running_loop().time()
                if now >= deadline:
                    break
                await asyncio.sleep(deadline - now)
            arm = self._first_at.get(key)
            waited = (
                asyncio.get_running_loop().time() - arm if arm is not None else 0.0
            )
            self._first_at.pop(key, None)
            self._deadline.pop(key, None)
            self._ensure_worker(key, waited_s=waited)
        finally:
            if self._timers.get(key) is asyncio.current_task():
                del self._timers[key]

    def _ensure_worker(self, key: TopicKey, *, waited_s: float) -> None:
        existing = self._workers.get(key)
        if existing is not None and not existing.done():
            return
        task = asyncio.create_task(self._worker(key, waited_s=waited_s))
        self._workers[key] = task
        self._track(task)

    async def _worker(self, key: TopicKey, *, waited_s: float) -> None:
        first = True
        try:
            async with self._lock(key):
                streak = 0
                while True:
                    self._pending[key] = False
                    lines = await self._queue.peek(key, MAX_BATCH_LINES)
                    if not lines:
                        if self._pending.get(key):
                            continue  # a line landed during the peek — re-drain
                        break
                    runner = self._runners.get(lines[0].surface)
                    if runner is None:
                        logger.error(
                            "topic_runner_missing",
                            surface=lines[0].surface,
                            chat_id=key.chat_id,
                            thread_id=key.thread_id,
                        )
                        break  # wiring bug — keep the lines for the fixed process
                    info = BatchInfo(
                        waited_s=waited_s if first else 0.0, rebuild_streak=streak
                    )
                    first = False
                    logger.info(
                        "topic_batch_started",
                        chat_id=key.chat_id,
                        thread_id=key.thread_id,
                        size=len(lines),
                        waited_s=info.waited_s,
                        rebuild_streak=streak,
                    )
                    try:
                        outcome = await runner(key, lines, info)
                    except Exception:
                        logger.exception(
                            "topic_batch_failed",
                            chat_id=key.chat_id,
                            thread_id=key.thread_id,
                        )
                        break  # restart-safe retry — no commit
                    if outcome is TurnOutcome.REBUILD:
                        streak += 1
                        if streak > MAX_REBUILD_STREAK:
                            logger.warning(
                                "brain_dialog_rebuild_streak_capped",
                                chat_id=key.chat_id,
                                thread_id=key.thread_id,
                            )
                        continue  # peek returns old + new lines
                    await self._queue.commit(key, len(lines))
                    streak = 0
        finally:
            self._prune_if_idle(key)

    def _prune_if_idle(self, key: TopicKey) -> None:
        if self._workers.get(key) is asyncio.current_task():
            del self._workers[key]
        lock = self._locks.get(key)
        if key not in self._timers and (lock is None or not lock.locked()):
            self._locks.pop(key, None)
            self._first_at.pop(key, None)
            self._deadline.pop(key, None)
            self._pending.pop(key, None)

    def _spawn(self, coro: Awaitable[None]) -> None:
        task = asyncio.ensure_future(coro)
        self._track(task)

    def _track(self, task: asyncio.Task[None]) -> None:
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        task.add_done_callback(self._on_task_done)

    @staticmethod
    def _on_task_done(task: asyncio.Task[None]) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.error("topic_turns_task_failed", exc_info=exc)
