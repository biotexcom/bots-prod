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
from dataclasses import dataclass, field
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

# ф6 T15: a stale ✅ (buffered lines arrived under the confirm) is re-queued as
# this INPUT line so the person's intent survives — the brain re-presents the
# confirm on the fuller picture instead of a ghost commit. Interface token: the
# doctor/lab brains match this exact bracketed text (dev-ai-brain drift-lock).
SYNTHETIC_CONFIRM_PRESS = "[нажал ✅ на предыдущем экране подтверждения]"


class TurnOutcome(StrEnum):
    """What one batch turn did — the runner's verdict to the conductor."""

    POSTED = "posted"
    SILENT = "silent"
    REBUILD = "rebuild"
    DROPPED = "dropped"

    @property
    def commits_batch(self) -> bool:
        """Only a REBUILD keeps the lines queued — every other outcome trims
        them (self-documenting so a 5th member can't silently skip the
        commit-vs-not decision in `_worker`)."""
        return self is not TurnOutcome.REBUILD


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
    """The Redis LIST key holding a topic's buffered lines. Paired with
    `topic_key_from_queue_name` — change BOTH or `scan_pending` goes blind."""
    return f"brain_dialog:q:{key.chat_id}:{key.slot}"


def topic_key_from_queue_name(name: str) -> TopicKey:
    """Decode `queue_key_for`'s format (the pair of the encoder above).
    Chat ids are NEGATIVE — rsplit on the last two ':' only; slot 0 = General."""
    _, chat_s, slot_s = name.rsplit(":", 2)
    slot = int(slot_s)
    return TopicKey(chat_id=int(chat_s), thread_id=slot or None)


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

    async def has_newer_than(self, key: TopicKey, batch_size: int) -> bool:
        """The rebuild-before-send probe (shared by every batch runner): lines
        BEYOND `batch_size` arrived while the turn ran. Compared against the
        batch size, not zero — under peek-then-commit the batch's own
        uncommitted lines still sit in the queue during the turn (E2E-caught: a
        `> 0` probe rebuilt every batched turn until the cap)."""
        return await self.size(key) > batch_size

    async def scan_pending(self) -> list[TopicKey]:
        """Every topic key with a non-empty queue (startup recovery)."""
        keys: list[TopicKey] = []
        async for name in self._redis.scan_iter(match="brain_dialog:q:*", count=100):
            keys.append(topic_key_from_queue_name(name))
        return keys


@dataclass(slots=True)
class _TopicRuntime:
    """ONE topic's transient conductor state, held together on purpose (the
    post-work type review): lock / debounce / timer / worker / wake flag used
    to live in six parallel `TopicKey`-keyed dicts that only procedural
    discipline kept in sync — one entry makes the "must agree" invariant local.

    `pending` is the producer→consumer wake flag: a line landing in the
    worker's empty-peek→exit window sets it so the worker re-drains instead of
    stranding the line until the next submit (closes the dedup race).
    """

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    first_at: float | None = None
    deadline: float | None = None
    timer: asyncio.Task[None] | None = None
    worker: asyncio.Task[None] | None = None
    pending: bool = False


class TopicTurnConductor:
    """Process-local debounce timers + per-topic FIFO workers over the queue.

    Everything here dies with the process ON PURPOSE (D2) — the queue is the
    only durable state.
    """

    __slots__ = ("_queue", "_runners", "_tasks", "_topics")

    def __init__(self, queue: TopicTurnQueue) -> None:
        self._queue = queue
        self._runners: dict[str, TopicBatchRunner] = {}
        self._topics: dict[TopicKey, _TopicRuntime] = {}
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
        rt = self._rt(key)
        rt.pending = True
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
        if rt.first_at is None:
            rt.first_at = now
        rt.deadline = min(now + QUIET_WINDOW_S, rt.first_at + MAX_BATCH_WAIT_S)
        if urgent or length >= MAX_BATCH_LINES:
            waited = 0.0 if urgent else now - rt.first_at
            self._cancel_timer(rt)
            rt.first_at = None
            rt.deadline = None
            self._ensure_worker(key, waited_s=waited)
        elif rt.timer is None:
            self._spawn_timer(key)

    async def try_begin_exclusive(self, key: TopicKey) -> bool:
        """True = the topic lock is free AND its queue is empty — a ✅ press may
        run clean; False = stale (buffered lines or a turn in flight). Read-only:
        it does NOT acquire; `submit_exclusive` re-checks the lock as the TOCTOU
        belt (ф6 T15)."""
        if self._rt(key).lock.locked():
            return False
        return await self._queue.size(key) == 0

    def submit_exclusive(
        self, key: TopicKey, coro_factory: Callable[[], Awaitable[None]]
    ) -> bool:
        """Try-acquire the topic: run `coro_factory` under the topic lock when
        the lock is free, else return False (a worker batch or another
        exclusive run is in flight)."""
        rt = self._rt(key)
        if rt.lock.locked():
            return False

        async def _run() -> None:
            async with rt.lock:
                await coro_factory()

        self._spawn(_run(), key)
        return True

    def run_exclusive(
        self, key: TopicKey, coro_factory: Callable[[], Awaitable[None]]
    ) -> None:
        """Spawn a supervised task that AWAITS the topic lock (unlike
        `submit_exclusive`'s try-acquire), then runs `coro_factory` under it
        (f7 §4.5 step 4): an in-flight turn finishes first, then the press
        executes — a racing line neither blocks nor voids the press."""
        rt = self._rt(key)

        async def _run() -> None:
            async with rt.lock:
                await coro_factory()

        self._spawn(_run(), key)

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
            self._rt(key).pending = True
            self._ensure_worker(key, waited_s=0.0)

    async def shutdown(self) -> None:
        """Cancel every timer/worker/exclusive task (queued lines survive in
        Redis, D2). Every spawned task rides `_track` → `_tasks` holds them all."""
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    # -- internals ---------------------------------------------------------

    def _rt(self, key: TopicKey) -> _TopicRuntime:
        """Get-or-create the topic's runtime. Entries are NEVER popped:
        `Lock.release()` wakes a queued waiter via call_soon, so an
        "idle-looking" entry can still be referenced by a suspended waiter —
        popping it would let the next `_rt(key)` mint a SECOND Lock for the
        same topic and break the per-topic mutual exclusion (post-work reviewer
        finding, TOCTOU). Idle runtimes are tiny and bounded by the number of
        ever-active topics."""
        rt = self._topics.get(key)
        if rt is None:
            rt = self._topics[key] = _TopicRuntime()
        return rt

    def _cancel_timer(self, rt: _TopicRuntime) -> None:
        if rt.timer is not None:
            rt.timer.cancel()
            rt.timer = None

    def _spawn_timer(self, key: TopicKey) -> None:
        task = asyncio.create_task(self._timer(key))
        self._rt(key).timer = task
        self._track(task, key)

    async def _timer(self, key: TopicKey) -> None:
        rt = self._rt(key)
        try:
            while True:
                deadline = rt.deadline
                if deadline is None:
                    return
                now = asyncio.get_running_loop().time()
                if now >= deadline:
                    break
                await asyncio.sleep(deadline - now)
            arm = rt.first_at
            waited = asyncio.get_running_loop().time() - arm if arm is not None else 0.0
            rt.first_at = None
            rt.deadline = None
            self._ensure_worker(key, waited_s=waited)
        finally:
            if rt.timer is asyncio.current_task():
                rt.timer = None

    def _ensure_worker(self, key: TopicKey, *, waited_s: float) -> None:
        rt = self._rt(key)
        if rt.worker is not None and not rt.worker.done():
            return
        task = asyncio.create_task(self._worker(key, waited_s=waited_s))
        rt.worker = task
        self._track(task, key)

    async def _worker(self, key: TopicKey, *, waited_s: float) -> None:
        rt = self._rt(key)
        first = True
        try:
            async with rt.lock:
                streak = 0
                # The try covers peek/commit TOO, not just the runner call — a
                # Redis hiccup or a stale-schema line raising in `TopicLine.load`
                # must get the same context-rich log + keep-the-lines semantics
                # as a runner crash, not escape to the context-free task
                # supervisor (post-work silent-failure finding 1).
                while True:
                    try:
                        rt.pending = False
                        lines = await self._queue.peek(key, MAX_BATCH_LINES)
                        if not lines:
                            if rt.pending:
                                continue  # a line landed mid-peek — re-drain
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
                        outcome = await runner(key, lines, info)
                        if not outcome.commits_batch:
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
                    except Exception:
                        logger.exception(
                            "topic_batch_failed",
                            chat_id=key.chat_id,
                            thread_id=key.thread_id,
                        )
                        break  # restart-safe retry — no commit
        finally:
            self._prune_if_idle(key)

    def _prune_if_idle(self, key: TopicKey) -> None:
        rt = self._topics.get(key)
        if rt is None:  # pragma: no cover — a worker always has a runtime
            return
        if rt.worker is asyncio.current_task():
            rt.worker = None
        if rt.timer is None and not rt.lock.locked():
            # The runtime entry itself is NEVER popped (see `_rt`) — only the
            # debounce scalars reset; the Lock survives for any queued waiter.
            rt.first_at = None
            rt.deadline = None
            rt.pending = False

    def _spawn(self, coro: Awaitable[None], key: TopicKey) -> None:
        task = asyncio.ensure_future(coro)
        self._track(task, key)

    def _track(self, task: asyncio.Task[None], key: TopicKey) -> None:
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        task.add_done_callback(lambda t: self._on_task_done(t, key))

    @staticmethod
    def _on_task_done(task: asyncio.Task[None], key: TopicKey) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            # The last-resort supervisor for timers / exclusive runs — carries
            # the topic so an escaped failure is diagnosable without a traceback
            # dig (post-work silent-failure finding 6).
            logger.error(
                "topic_turns_task_failed",
                chat_id=key.chat_id,
                thread_id=key.thread_id,
                exc_info=exc,
            )
