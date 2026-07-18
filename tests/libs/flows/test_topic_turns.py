"""ф5а T2: the per-topic Redis line queue + debounce/FIFO conductor."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from structlog.testing import capture_logs

from libs.core.timezone import TASHKENT
from libs.flows import topic_turns
from libs.flows.topic_turns import (
    BatchInfo,
    TopicKey,
    TopicLine,
    TopicTurnConductor,
    TopicTurnQueue,
    TurnOutcome,
    queue_key_for,
    working_hours_elapsed,
)
from libs.models.enums import Surface

_KEY = TopicKey(chat_id=-100500, thread_id=7)


def _line(mid: int, text: str = "x") -> TopicLine:
    return TopicLine(
        message_id=mid,
        from_id=1000 + mid,
        text=text,
        surface=Surface.DOCTOR_OPERATOR.value,
        ts="2026-07-14T10:00:00+05:00",
    )


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


@pytest.fixture
def fast_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.01)
    monkeypatch.setattr(topic_turns, "MAX_BATCH_WAIT_S", 0.05)


async def _wait_for(cond: Callable[[], bool], timeout: float = 5.0) -> None:
    async def _poll() -> None:
        while not cond():
            await asyncio.sleep(0.005)

    await asyncio.wait_for(_poll(), timeout=timeout)


# -- queue ----------------------------------------------------------------


async def test_push_peek_commit_roundtrip_and_ttl(redis: FakeRedis) -> None:
    queue = TopicTurnQueue(redis)
    for mid in (1, 2, 3):
        await queue.push(_KEY, _line(mid))

    peeked = await queue.peek(_KEY, 20)
    assert [ln.message_id for ln in peeked] == [1, 2, 3]
    assert all(isinstance(ln, TopicLine) for ln in peeked)

    await queue.commit(_KEY, 2)
    remaining = await queue.peek(_KEY, 20)
    assert [ln.message_id for ln in remaining] == [3]
    assert await queue.size(_KEY) == 1
    assert await redis.ttl(queue_key_for(_KEY)) > 0


async def test_negative_chat_id_key_roundtrip_via_scan_pending(
    redis: FakeRedis,
) -> None:
    queue = TopicTurnQueue(redis)
    general = TopicKey(chat_id=-100777, thread_id=None)
    await queue.push(_KEY, _line(1))
    await queue.push(general, _line(2))

    pending = await queue.scan_pending()
    assert set(pending) == {_KEY, general}
    # the General key round-trips to thread_id=None (slot 0), not 0.
    assert next(k for k in pending if k.chat_id == -100777).thread_id is None


async def test_restart_survival(redis: FakeRedis) -> None:
    await TopicTurnQueue(redis).push(_KEY, _line(1))
    # A NEW queue object over the SAME server still sees the buffered line.
    reborn = TopicTurnQueue(redis)
    assert [ln.message_id for ln in await reborn.peek(_KEY, 20)] == [1]


# -- conductor ------------------------------------------------------------


async def test_quiet_window_batches_a_burst_into_one_runner_call(
    redis: FakeRedis, fast_windows: None
) -> None:
    calls: list[tuple[TopicLine, ...]] = []

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        calls.append(lines)
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    for mid in (1, 2, 3):
        await conductor.submit(_KEY, _line(mid))

    await _wait_for(lambda: len(calls) == 1)
    assert [ln.message_id for ln in calls[0]] == [1, 2, 3]
    while await conductor.queue.size(_KEY) != 0:
        await asyncio.sleep(0.005)
    assert await conductor.queue.size(_KEY) == 0
    await conductor.shutdown()


async def test_continuous_chatter_still_flushes_at_the_batch_wait_cap(
    redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ф5а post-work mutation gap: the deadline is `min(quiet, first + cap)` —
    a topic that never goes quiet (each line re-arms the window) MUST still
    flush at MAX_BATCH_WAIT_S, not wait for silence."""
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.05)
    monkeypatch.setattr(topic_turns, "MAX_BATCH_WAIT_S", 0.15)
    # Take the size-flush escape hatch away — ONLY the wait cap may fire here.
    monkeypatch.setattr(topic_turns, "MAX_BATCH_LINES", 10_000)
    fired = asyncio.Event()

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        fired.set()
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)

    async def _chatter() -> None:
        mid = 0
        while not fired.is_set():
            mid += 1
            await conductor.submit(_KEY, _line(mid))
            await asyncio.sleep(0.02)  # < QUIET_WINDOW_S — never a quiet gap

    chatter = asyncio.create_task(_chatter())
    try:
        await asyncio.wait_for(fired.wait(), timeout=1.0)
    finally:
        chatter.cancel()
        await asyncio.gather(chatter, return_exceptions=True)
        await conductor.shutdown()


async def test_urgent_flushes_immediately(
    redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Long window — only the urgent flag can flush this fast.
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 30.0)
    done = asyncio.Event()

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        done.set()
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.submit(_KEY, _line(1), urgent=True)
    await asyncio.wait_for(done.wait(), timeout=2)
    await conductor.shutdown()


async def test_line_landing_mid_run_is_never_dropped_and_runs_after(
    redis: FakeRedis, fast_windows: None
) -> None:
    entries = 0
    max_concurrent = 0
    seen: list[list[int]] = []
    first_running = asyncio.Event()
    release = asyncio.Event()

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        nonlocal entries, max_concurrent
        entries += 1
        max_concurrent = max(max_concurrent, entries)
        seen.append([ln.message_id for ln in lines])
        if len(seen) == 1:
            first_running.set()
            await release.wait()  # hold the first turn open
        entries -= 1
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.submit(_KEY, _line(1))
    await asyncio.wait_for(first_running.wait(), timeout=2)
    # A line lands WHILE the first turn is still executing.
    await conductor.submit(_KEY, _line(2))
    release.set()

    await _wait_for(lambda: len(seen) == 2)
    assert seen == [[1], [2]]  # FIFO, the late line ran after
    assert max_concurrent == 1  # never two turns at once
    await conductor.shutdown()


async def test_rebuild_loops_with_old_plus_new_lines_then_caps(
    redis: FakeRedis, fast_windows: None
) -> None:
    queue = TopicTurnQueue(redis)
    conductor = TopicTurnConductor(queue)
    force_posts: list[bool] = []
    sizes: list[int] = []

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        sizes.append(len(lines))
        force_posts.append(info.force_post)
        if len(force_posts) == 1:
            await queue.push(key, _line(2))  # a new line the rebuild must include
        if len(force_posts) <= 3:
            return TurnOutcome.REBUILD
        return TurnOutcome.POSTED

    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    with capture_logs() as logs:
        await conductor.submit(_KEY, _line(1), urgent=True)
        await _wait_for(lambda: len(force_posts) == 4)
        await _wait_for(lambda: True)

    assert sizes[1] >= 2  # the 2nd call saw the old + the new line
    assert force_posts == [False, False, False, True]  # cap flips force_post
    capped = [
        row for row in logs if row["event"] == "brain_dialog_rebuild_streak_capped"
    ]
    assert len(capped) == 1
    await conductor.shutdown()


async def test_crash_before_commit_replays_the_batch_on_startup_flush(
    redis: FakeRedis, fast_windows: None
) -> None:
    attempts = 0

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("boom before commit")
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.submit(_KEY, _line(1), urgent=True)
    await _wait_for(lambda: attempts == 1)
    # the raise left the line uncommitted — still in Redis.
    assert await conductor.queue.size(_KEY) == 1

    with capture_logs() as logs:
        await conductor.flush_pending_on_startup()
        await _wait_for(lambda: attempts == 2)
        await _wait_for(lambda: True)

    assert await conductor.queue.size(_KEY) == 0  # replayed and committed
    assert any(row["event"] == "topic_queue_recovered" for row in logs)
    await conductor.shutdown()


async def test_runner_missing_logs_error_and_preserves_the_queue(
    redis: FakeRedis, fast_windows: None
) -> None:
    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    # NO runner registered for the surface.
    with capture_logs() as logs:
        await conductor.submit(_KEY, _line(1), urgent=True)
        await _wait_for(lambda: any(r["event"] == "topic_runner_missing" for r in logs))
    assert await conductor.queue.size(_KEY) == 1  # lines preserved
    await conductor.shutdown()


async def test_size_flush_fires_at_exactly_max_batch_lines(
    redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ф5а post-work coverage gap: the `length >= MAX_BATCH_LINES` boundary —
    N-1 lines wait out the (long) debounce, the N-th flushes immediately."""
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 30.0)
    monkeypatch.setattr(topic_turns, "MAX_BATCH_WAIT_S", 60.0)
    monkeypatch.setattr(topic_turns, "MAX_BATCH_LINES", 3)
    fired = asyncio.Event()

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        fired.set()
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.submit(_KEY, _line(1))
    await conductor.submit(_KEY, _line(2))
    await asyncio.sleep(0.05)
    assert not fired.is_set()  # N-1 lines: still debouncing
    await conductor.submit(_KEY, _line(3))  # the N-th — size flush
    await asyncio.wait_for(fired.wait(), timeout=2)
    await conductor.shutdown()


async def test_shutdown_cancels_an_in_flight_worker(
    redis: FakeRedis, fast_windows: None
) -> None:
    """ф5а post-work coverage gap: D2's «workers die with the process» — a
    worker held mid-turn must be CANCELLED by shutdown(), not leaked."""
    running = asyncio.Event()

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        running.set()
        await asyncio.Event().wait()  # hold the turn open forever
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.submit(_KEY, _line(1), urgent=True)
    await asyncio.wait_for(running.wait(), timeout=2)
    worker = conductor._topics[_KEY].worker
    assert worker is not None
    await conductor.shutdown()
    assert worker.cancelled()
    assert await conductor.queue.size(_KEY) == 1  # the line survived in Redis


async def test_line_landing_in_the_empty_peek_window_is_redrained(
    redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ф5а post-work coverage gap: the `_pending` wake flag — a line landing in
    the worker's empty-peek→exit window is drained by the SAME worker run, not
    stranded until the next unrelated submit."""
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 30.0)  # no timer rescue
    handled = asyncio.Event()
    conductor: TopicTurnConductor

    class RacingQueue(TopicTurnQueue):
        """First peek reports empty AFTER a line has landed + set `_pending` —
        the exact empty-peek↔new-submit window the wake flag closes."""

        __slots__ = ("_raced",)

        def __init__(self, r: FakeRedis) -> None:
            super().__init__(r)
            self._raced = False

        async def peek(self, key: TopicKey, limit: int) -> tuple[TopicLine, ...]:
            if not self._raced:
                self._raced = True
                await conductor.submit(_KEY, _line(1))  # lands + sets _pending
                return ()  # ...but this read reports empty
            return await super().peek(key, limit)

    conductor = TopicTurnConductor(RacingQueue(redis))

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        handled.set()
        return TurnOutcome.POSTED

    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    conductor._ensure_worker(_KEY, waited_s=0.0)
    await asyncio.wait_for(handled.wait(), timeout=2)
    await conductor.shutdown()


# -- run_exclusive (f7 Task 2) ---------------------------------------------


async def test_run_exclusive_waits_for_inflight_turn_then_runs(
    redis: FakeRedis, fast_windows: None
) -> None:
    """run_exclusive AWAITS the topic lock (never a try-acquire): an
    in-flight turn finishes first, then the press body executes."""
    running = asyncio.Event()
    release = asyncio.Event()

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        running.set()
        await release.wait()
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.submit(_KEY, _line(1), urgent=True)
    await asyncio.wait_for(running.wait(), timeout=2)

    ran = asyncio.Event()

    async def factory() -> None:
        ran.set()

    conductor.run_exclusive(_KEY, factory)
    await asyncio.sleep(0.05)
    assert not ran.is_set()  # strictly AFTER the in-flight batch releases
    release.set()
    await asyncio.wait_for(ran.wait(), timeout=2)
    await conductor.shutdown()


async def test_run_exclusive_failure_is_supervised(redis: FakeRedis) -> None:
    conductor = TopicTurnConductor(TopicTurnQueue(redis))

    async def factory() -> None:
        msg = "boom"
        raise RuntimeError(msg)

    with capture_logs() as logs:
        conductor.run_exclusive(_KEY, factory)
        await _wait_for(
            lambda: any(r["event"] == "topic_turns_task_failed" for r in logs)
        )
    await conductor.shutdown()


# -- f7 Task 11: TopicLine schema evolution + the album-debounce pin ----------


def test_topic_line_roundtrips_file_fields_and_loads_old_json() -> None:
    line = TopicLine(
        message_id=1,
        from_id=2,
        text="c",
        surface="doctor_operator",
        ts="2026-07-16T10:00:00+05:00",
        file_id="f-1",
        file_kind="photo",
    )
    again = TopicLine.load(line.dump())
    assert again.file_id == "f-1" and again.file_kind == "photo"
    # backwards-read: a line queued by the OLD process (no new keys) loads.
    import json as _json

    old = _json.dumps(
        {
            "message_id": 1,
            "from_id": 2,
            "text": "c",
            "surface": "doctor_operator",
            "ts": "2026-07-16T10:00:00+05:00",
            "reply_to_message_id": None,
            "reply_quote": None,
        }
    )
    loaded = TopicLine.load(old)
    assert loaded.file_id is None and loaded.file_kind is None


async def test_album_lands_in_one_batch(
    redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Clarify 11: media-group items arrive within milliseconds — the debounce
    lands them in ONE batch by construction (two submits 50 ms apart → one
    runner call)."""
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.2)
    monkeypatch.setattr(topic_turns, "MAX_BATCH_WAIT_S", 1.0)
    calls: list[tuple[TopicLine, ...]] = []

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        calls.append(lines)
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.submit(_KEY, _line(1))
    await asyncio.sleep(0.05)
    await conductor.submit(_KEY, _line(2))
    await _wait_for(lambda: len(calls) >= 1)
    await asyncio.sleep(0.3)  # no second batch may fire
    assert len(calls) == 1
    assert [ln.message_id for ln in calls[0]] == [1, 2]
    await conductor.shutdown()


# -- f8a §4.5: FAILED outcome + retry alarm + heartbeat + working hours --------


async def test_failed_outcome_keeps_lines_and_arms_backoff(
    redis: FakeRedis, fast_windows: None
) -> None:
    conductor = TopicTurnConductor(TopicTurnQueue(redis))

    async def runner(key: TopicKey, lines: object, info: BatchInfo) -> TurnOutcome:
        return TurnOutcome.FAILED

    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    with capture_logs() as logs:
        await conductor.submit(_KEY, _line(1))
        await _wait_for(
            lambda: any(e["event"] == "topic_retry_armed" for e in logs)
        )
    # a FAILED turn does NOT consume the batch — the line stays queued
    assert await conductor.queue.size(_KEY) == 1
    rt = conductor._rt(_KEY)
    assert rt.failure_streak == 1
    assert rt.next_retry_at is not None
    armed = next(e for e in logs if e["event"] == "topic_retry_armed")
    assert armed["delay_s"] == 60.0  # backoff position 1
    await conductor.shutdown()


async def test_backoff_escalates_and_caps_at_an_hour(redis: FakeRedis) -> None:
    # Coverage gap proven by the post-work test-analyzer (a cap-breaking mutant
    # survived): the delay must walk 60→300→900→1800→3600 and STAY at 3600 for
    # every later consecutive failure — never wrap back to 60 mid-outage.
    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    rt = conductor._rt(_KEY)
    delays: list[float] = []
    with capture_logs() as logs:
        for _ in range(6):
            conductor._arm_retry(rt, _KEY)
    delays = [e["delay_s"] for e in logs if e["event"] == "topic_retry_armed"]
    assert delays == [60.0, 300.0, 900.0, 1800.0, 3600.0, 3600.0]
    await conductor.shutdown()


async def test_retry_pending_respects_backoff_then_spawns(redis: FakeRedis) -> None:
    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    calls: list[int] = []

    async def runner(key: TopicKey, lines: object, info: BatchInfo) -> TurnOutcome:
        calls.append(1)
        return TurnOutcome.POSTED

    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    await conductor.queue.push(_KEY, _line(1))
    rt = conductor._rt(_KEY)
    rt.failure_streak = 1
    rt.next_retry_at = asyncio.get_running_loop().time() + 1000  # not elapsed
    await conductor.retry_pending()
    assert calls == []  # backoff not elapsed — no worker
    rt.next_retry_at = asyncio.get_running_loop().time() - 1  # elapsed
    with capture_logs() as logs:
        await conductor.retry_pending()
        await _wait_for(lambda: len(calls) == 1)
    assert any(e["event"] == "topic_retry_attempt" for e in logs)
    await conductor.shutdown()


async def test_recovery_resets_streak_and_touches_heartbeat(redis: FakeRedis) -> None:
    queue = TopicTurnQueue(redis)
    conductor = TopicTurnConductor(queue)

    async def runner(key: TopicKey, lines: object, info: BatchInfo) -> TurnOutcome:
        return TurnOutcome.POSTED

    conductor.register_runner(Surface.DOCTOR_OPERATOR, runner)
    rt = conductor._rt(_KEY)
    rt.failure_streak = 3  # a prior outage
    await queue.push(_KEY, _line(1))
    with capture_logs() as logs:
        conductor._ensure_worker(_KEY, waited_s=0.0)
        await _wait_for(lambda: rt.failure_streak == 0)
    assert any(e["event"] == "topic_retry_recovered" for e in logs)
    assert await queue.heartbeat_at() is not None
    await conductor.shutdown()


async def test_heartbeat_roundtrip_iso_tashkent(
    redis: FakeRedis, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import datetime

    frozen = datetime(2026, 7, 17, 10, 0, tzinfo=TASHKENT)
    monkeypatch.setattr(topic_turns, "now_tashkent", lambda: frozen)
    queue = TopicTurnQueue(redis)
    assert await queue.heartbeat_at() is None
    await queue.touch_heartbeat()
    hb = await queue.heartbeat_at()
    assert hb == frozen  # tz-aware Tashkent ISO round-trips exactly


@pytest.mark.parametrize(
    ("since", "now", "hours"),
    [
        # same day, wholly inside the window
        ((7, 17, 10, 0), (7, 17, 12, 0), 2.0),
        # before the window opens — nothing counts
        ((7, 17, 7, 0), (7, 17, 8, 0), 0.0),
        # spans the 09:00 open — only 09:00→10:00 counts
        ((7, 17, 8, 0), (7, 17, 10, 0), 1.0),
        # overnight: 20:00→21:00 (1h) + 09:00→10:00 next day (1h)
        ((7, 17, 20, 0), (7, 18, 10, 0), 2.0),
        # multi-day: 20:00 d1 (1h) + full d2 (12h) + full d3 (12h)
        ((7, 17, 20, 0), (7, 19, 21, 0), 25.0),
    ],
)
def test_working_hours_elapsed(
    since: tuple[int, int, int, int],
    now: tuple[int, int, int, int],
    hours: float,
) -> None:
    from datetime import datetime

    s = datetime(2026, since[0], since[1], since[2], since[3], tzinfo=TASHKENT)
    n = datetime(2026, now[0], now[1], now[2], now[3], tzinfo=TASHKENT)
    assert working_hours_elapsed(s, n).total_seconds() == pytest.approx(hours * 3600)
