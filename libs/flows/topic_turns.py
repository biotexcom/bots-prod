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
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, NamedTuple

import structlog

from libs.core.timezone import TASHKENT, now_tashkent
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

# f8a §4.5: a group turn that FAILED (engine error) is retried on an escalating
# backoff — 1min → 5 → 15 → 30 → 60, then capped. The conductor arms the delay;
# a cron (`retry_pending`) + startup flush wake the topic when it elapses.
_RETRY_BACKOFF_S: tuple[float, ...] = (60.0, 300.0, 900.0, 1800.0, 3600.0)
# The Redis heartbeat the watchman reads — refreshed after every committed turn.
TURN_HEARTBEAT_KEY = "observer:last_turn_done"


# The clinic's working window (Tashkent) — the watchman only pages inside it.
class WorkingDay(NamedTuple):
    """Named hours (post-work review: the bare 2-tuple read as magic numbers)."""

    start_hour: int
    end_hour: int


WORKING_DAY = WorkingDay(start_hour=9, end_hour=21)


def working_hours_elapsed(since: datetime, now: datetime) -> timedelta:
    """The wall time between `since` and `now` that fell inside the daily
    09:00–21:00 Tashkent working window (f8a §4.5 watchman). A stall that spans a
    night counts only the working hours — a queue that went quiet at 20:00 is not
    "2 working hours stale" until 10:00 the next day."""
    if now <= since:
        return timedelta()
    lo, hi = WORKING_DAY.start_hour, WORKING_DAY.end_hour
    total = timedelta()
    since_t = since.astimezone(TASHKENT)
    now_t = now.astimezone(TASHKENT)
    day = since_t.replace(hour=0, minute=0, second=0, microsecond=0)
    while day <= now_t:
        window_start = day.replace(hour=lo)
        window_end = day.replace(hour=hi)
        lap_start = max(window_start, since_t)
        lap_end = min(window_end, now_t)
        if lap_end > lap_start:
            total += lap_end - lap_start
        day += timedelta(days=1)
    return total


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
    FAILED = "failed"  # f8a §4.5: an engine error on a GROUP turn — retried

    @property
    def commits_batch(self) -> bool:
        """A REBUILD (newer lines landed) and a FAILED (engine error, retry
        pending) keep the lines queued; every other outcome trims them
        (self-documenting so a new member can't silently skip the
        commit-vs-not decision in `_worker`)."""
        return self not in (TurnOutcome.REBUILD, TurnOutcome.FAILED)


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
    # f7 §4.13 — a captioned media line carries its file (add-with-default is
    # the SAFE schema direction; never remove/rename — `topic-turns.md`).
    file_id: str | None = None
    file_kind: str | None = None
    # queue №9 (C22) — this line is answered ALONE, so the reply can anchor to
    # ITS subject. Set by a surface that escalates file-by-file; the default
    # False keeps every batching surface (the doctor) byte-identical.
    own_batch: bool = False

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
                "file_id": self.file_id,
                "file_kind": self.file_kind,
                "own_batch": self.own_batch,
            }
        )

    @classmethod
    def load(cls, raw: str) -> TopicLine:
        """Rebuild a line from its stored JSON string."""
        return cls(**json.loads(raw))


def cut_at_own_batch(lines: Sequence[TopicLine]) -> tuple[TopicLine, ...]:
    """Trim a peeked batch so an `own_batch` line is answered ALONE (C22).

    The conductor batches a topic's buffered lines into ONE runner call — right
    for a burst of human chatter, wrong for a pack of files the code escalated
    one by one: the brain would answer all of them in a single message anchored
    to nothing (queue №9, «one reply per file»). The cut keeps the head intact
    and stops at the first `own_batch` line past position 0; when the head itself
    claims its own batch, the batch is exactly that one line. The remainder stays
    QUEUED — `commit(key, len(lines))` trims only what actually ran."""
    for i, line in enumerate(lines):
        if line.own_batch:
            return tuple(lines[: i + 1] if i == 0 else lines[:i])
    return tuple(lines)


@dataclass(frozen=True, slots=True)
class BatchInfo:
    """The conductor's per-batch context handed to the runner."""

    waited_s: float
    rebuild_streak: int
    failure_streak: int = 0  # f8a §4.5: consecutive FAILED turns before this one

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
    """Redis ops for the topic engine — the durable, restart-safe line buffer
    (LIST) plus the observer heartbeat the watchman reads (f8a §4.5)."""

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def touch_heartbeat(self) -> None:
        """Stamp the last-committed-turn heartbeat (Tashkent ISO) — the watchman
        reads it to tell a quiet-but-alive engine from a dead one."""
        await self._redis.set(TURN_HEARTBEAT_KEY, now_tashkent().isoformat())

    async def heartbeat_at(self) -> datetime | None:
        """The last committed-turn time, or None (never a turn / key aged out)."""
        raw = await self._redis.get(TURN_HEARTBEAT_KEY)
        return datetime.fromisoformat(raw) if raw else None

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
    # f8a §4.5: the FAILED-turn retry state — consecutive failures and the loop
    # time the next retry may fire (survives `_prune_if_idle` — a retry is due).
    failure_streak: int = 0
    next_retry_at: float | None = None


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

    def run_exclusive(
        self, key: TopicKey, coro_factory: Callable[[], Awaitable[None]]
    ) -> None:
        """Spawn a supervised task that AWAITS the topic lock (f7 §4.5 step 4 —
        never a try-acquire), then runs `coro_factory` under it: an in-flight
        turn finishes first, then the press executes — a racing line neither
        blocks nor voids the press (the observer supersedes later)."""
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
                        # C22: the peek is a BURST; the cut is what turns N
                        # code-escalated files into N anchored turns.
                        lines = cut_at_own_batch(
                            await self._queue.peek(key, MAX_BATCH_LINES)
                        )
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
                            waited_s=waited_s if first else 0.0,
                            rebuild_streak=streak,
                            failure_streak=rt.failure_streak,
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
                        if outcome is TurnOutcome.FAILED:
                            # f8a §4.5: the engine already logged (paged on the
                            # first failure, INFO on retries) — silent to the
                            # group, batch NOT consumed. Arm the backoff + break.
                            self._arm_retry(rt, key)
                            break
                        if not outcome.commits_batch:  # REBUILD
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
                        await self._on_commit(rt, key)
                    except Exception:
                        # A RUNNER CRASH (peek/commit/runner code raised) — page on
                        # the 0→1 transition, INFO after; arm the same backoff.
                        self._arm_retry(rt, key)
                        self._log_runner_crash(rt, key)
                        break  # restart-safe retry — no commit
        finally:
            self._prune_if_idle(key)

    async def _on_commit(self, rt: _TopicRuntime, key: TopicKey) -> None:
        """After a committed turn (f8a §4.5): clear any failure streak (log the
        recovery) and refresh the watchman heartbeat."""
        if rt.failure_streak > 0:
            logger.info(
                "topic_retry_recovered",
                chat_id=key.chat_id,
                thread_id=key.thread_id,
                streak=rt.failure_streak,
            )
            rt.failure_streak = 0
            rt.next_retry_at = None
        await self._queue.touch_heartbeat()

    def _log_runner_crash(self, rt: _TopicRuntime, key: TopicKey) -> None:
        """Page the error topic on the 0→1 failure transition, INFO after (called
        inside the except block so `logger.exception`/`exc_info` see the crash)."""
        if rt.failure_streak == 1:
            logger.exception(
                "topic_batch_failed", chat_id=key.chat_id, thread_id=key.thread_id
            )
        else:
            logger.info(
                "topic_batch_failed",
                chat_id=key.chat_id,
                thread_id=key.thread_id,
                streak=rt.failure_streak,
                exc_info=True,
            )

    def _arm_retry(self, rt: _TopicRuntime, key: TopicKey) -> None:
        """f8a §4.5: a FAILED turn bumps the streak and schedules the next retry
        on the escalating backoff (60→300→900→1800→3600 s, capped)."""
        rt.failure_streak += 1
        delay = _RETRY_BACKOFF_S[min(rt.failure_streak, len(_RETRY_BACKOFF_S)) - 1]
        rt.next_retry_at = asyncio.get_running_loop().time() + delay
        logger.info(
            "topic_retry_armed",
            chat_id=key.chat_id,
            thread_id=key.thread_id,
            streak=rt.failure_streak,
            delay_s=delay,
        )

    async def retry_pending(self) -> None:
        """f8a §4.5 retry alarm (a 1/min cron drives this): wake every queued
        topic whose backoff has elapsed and has no live worker/timer. A topic
        with lines but no armed retry (a stranded startup queue) spawns at once."""
        now = asyncio.get_running_loop().time()
        for key in await self._queue.scan_pending():
            rt = self._rt(key)
            if rt.worker is not None and not rt.worker.done():
                continue  # a live worker owns it
            if rt.timer is not None:
                continue  # a debounce timer will spawn it
            if rt.next_retry_at is not None and now < rt.next_retry_at:
                continue  # backoff not elapsed yet
            logger.info(
                "topic_retry_attempt",
                chat_id=key.chat_id,
                thread_id=key.thread_id,
                streak=rt.failure_streak,
            )
            self._ensure_worker(key, waited_s=0.0)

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
