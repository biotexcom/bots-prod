"""DialogRecorder + DialogHandle: synchronous seq, FIFO fire-and-forget writes,
drop-on-failure, drain, registry reuse/displace, restart re-attach. Real worker
DB for the write-through cases; a MagicMock pool for the swallow-failure case."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import asyncpg
import pytest
import structlog

from libs.llm.capture.model import DialogMeta, DialogOutcome, TurnActor, TurnKind
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo
from libs.models.enums import Surface

# timeout: a drain() join-before-cancel ordering regression HANGS rather than
# fails red (pr-test-analyzer) — the marker turns a hang into a clean failure.
pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]


def _meta(**over: object) -> DialogMeta:
    base: dict[str, object] = {
        "surface": Surface.QA,
        "party": "manager",
        "flow_run_id": f"f-{uuid4()}",
        "initiator_id": 1,
    }
    base.update(over)
    return DialogMeta(**base)  # type: ignore[arg-type]


class _GatedRepo(BrainDialogsRepo):
    """find_or_create that parks the FIRST caller until the SECOND arrives, so
    two concurrent opens are both past open()'s pre-check before either
    registers — the exact interleaving of the TOCTOU race."""

    __slots__ = ("_gate", "_seen")

    def __init__(self, pool: asyncpg.Pool) -> None:
        super().__init__(pool)
        self._gate = asyncio.Event()
        self._seen = 0

    async def find_or_create(self, meta: DialogMeta) -> tuple[int, int]:
        self._seen += 1
        if self._seen == 1:
            await self._gate.wait()
        else:
            self._gate.set()
        return await super().find_or_create(meta)


async def test_sync_seq_under_interleaved_enqueues(test_pool: asyncpg.Pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    meta = _meta()
    handle = await recorder.open(meta)
    seqs = [
        handle.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "a"}),
        handle.record_turn(TurnActor.BRAIN, TurnKind.BRAIN_REPLY, {"text": "b"}),
        handle.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "c"}),
    ]
    assert seqs == [1, 2, 3]  # assigned synchronously, no await between
    handle.close(DialogOutcome.CANCELLED)
    await recorder.drain()
    rows = await test_pool.fetch(
        "SELECT seq, kind FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 ORDER BY seq",
        handle.dialog_id,
    )
    assert [(r["seq"], r["kind"]) for r in rows] == [
        (1, "message"),
        (2, "brain_reply"),
        (3, "message"),
    ]


async def test_open_reuses_registered_handle_same_flow(
    test_pool: asyncpg.Pool,
) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    meta = _meta(dialog_key=42)
    h1 = await recorder.open(meta)
    h1.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "a"})
    h2 = await recorder.open(meta)
    assert h2 is h1
    seq = h2.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "b"})
    assert seq == 2  # no seq reset on re-open
    h1.close(DialogOutcome.CANCELLED)
    await recorder.drain()


async def test_open_displaces_stale_handle(test_pool: asyncpg.Pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    old = await recorder.open(_meta(dialog_key=7))
    with structlog.testing.capture_logs() as logs:
        new = await recorder.open(_meta(dialog_key=7))  # same key, new flow
    assert new is not old
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT outcome FROM call_bot.brain_dialogs WHERE id = $1",
        old.dialog_id,
    )
    assert row is not None and row["outcome"] == "cancelled"
    assert any(e["event"] == "dialog_capture_handle_overwritten" for e in logs)


async def test_close_for_absent_key_is_noop(test_pool: asyncpg.Pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    # ф3 Variant A: close_for now takes operator_id too.
    recorder.close_for(Surface.QA, 999, 999, DialogOutcome.CANCELLED)  # no raise
    await recorder.drain()


async def test_two_operators_one_topic_distinct_dialogs(
    test_pool: asyncpg.Pool,
) -> None:
    # ф3 carry-in 1 (Variant A): two lab operators typing in ONE topic (same
    # dialog_key) open TWO distinct dialogs; operator A's ✅ closes ONLY A's row.
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    a = _meta(
        surface=Surface.LAB_OPERATOR, party="lab", dialog_key=500, initiator_id=11
    )
    b = _meta(
        surface=Surface.LAB_OPERATOR, party="lab", dialog_key=500, initiator_id=22
    )
    ha = await recorder.open(a)
    hb = await recorder.open(b)
    assert ha.dialog_id != hb.dialog_id
    assert a.registry_key != b.registry_key

    recorder.close_for(Surface.LAB_OPERATOR, 500, 11, DialogOutcome.CONFIRMED)
    await recorder.drain()

    outcomes = {
        r["id"]: r["outcome"]
        for r in await test_pool.fetch(
            "SELECT id, outcome FROM call_bot.brain_dialogs WHERE id = ANY($1)",
            [ha.dialog_id, hb.dialog_id],
        )
    }
    assert outcomes[ha.dialog_id] == "confirmed"
    assert outcomes[hb.dialog_id] is None  # B's dialog is still open


async def test_close_meta_matches_open_key(test_pool: asyncpg.Pool) -> None:
    # ф3 carry-in 3: close_meta pops meta.registry_key — the SAME object open()
    # registered under, so open-key and close-key can never drift.
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    meta = _meta(dialog_key=77)
    await recorder.open(meta)
    assert meta.registry_key in recorder._open_by_key
    recorder.close_meta(meta, DialogOutcome.ANSWERED)
    assert meta.registry_key not in recorder._open_by_key
    await recorder.drain()


async def test_write_failure_swallowed() -> None:
    pool = MagicMock()
    pool.execute = AsyncMock(side_effect=asyncpg.PostgresError("boom"))
    pool.fetchval = AsyncMock(side_effect=[7, 0])
    recorder = DialogRecorder(BrainDialogsRepo(pool))
    with structlog.testing.capture_logs() as logs:
        handle = await recorder.open(_meta())
        handle.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "a"})
        handle.close(DialogOutcome.CANCELLED)
        await recorder.drain()  # must not raise
    assert any(
        e["event"] == "dialog_capture_write_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_try_open_degrades_on_db_failure() -> None:
    pool = MagicMock()
    pool.fetchval = AsyncMock(side_effect=asyncpg.PostgresError("db down"))
    recorder = DialogRecorder(BrainDialogsRepo(pool))
    with structlog.testing.capture_logs() as logs:
        handle = await recorder.try_open(_meta())  # must NOT raise
    assert handle is None  # degraded — capture never breaks the answer path
    assert any(e["event"] == "dialog_capture_open_failed" for e in logs)


async def test_handle_reattach_continues_seq_after_restart(
    test_pool: asyncpg.Pool,
) -> None:
    meta = _meta(dialog_key=555)
    recorder1 = DialogRecorder(BrainDialogsRepo(test_pool))
    h1 = await recorder1.open(meta)
    h1.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "a"})
    h1.record_turn(TurnActor.BRAIN, TurnKind.BRAIN_REPLY, {"text": "b"})
    await recorder1.drain()  # simulated restart — writes land, consumers stop
    recorder2 = DialogRecorder(BrainDialogsRepo(test_pool))
    h2 = await recorder2.open(meta)  # same flow_run_id
    seq = h2.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "c"})
    assert seq == 3
    h2.close(DialogOutcome.CANCELLED)
    await recorder2.drain()


async def test_close_is_idempotent_per_handle(test_pool: asyncpg.Pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_meta())
    handle.close(DialogOutcome.CONFIRMED)
    handle.close(DialogOutcome.CANCELLED)  # second close: no-op, must NOT raise
    assert handle.is_closed
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT outcome FROM call_bot.brain_dialogs WHERE id = $1",
        handle.dialog_id,
    )
    assert row is not None and row["outcome"] == "confirmed"  # first verdict wins


async def test_merge_context_once_enqueues_at_most_one(
    test_pool: asyncpg.Pool,
) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_meta())
    handle.merge_context_once({"model": "opus"})
    handle.merge_context_once({"model": "sonnet"})  # ignored — already merged
    assert handle._queue.qsize() == 1  # only the first merge was enqueued
    handle.close(DialogOutcome.CANCELLED)
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT context FROM call_bot.brain_dialogs WHERE id = $1",
        handle.dialog_id,
    )
    assert row is not None and row["context"]["model"] == "opus"  # first wins


async def test_write_after_close_is_dropped_not_raised(
    test_pool: asyncpg.Pool,
) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_meta())
    handle.close(DialogOutcome.CANCELLED)  # shuts the queue
    # A racing late write from an orphaned stream must be a silent DROP, never a
    # QueueShutDown escaping onto the answer path.
    handle.record_turn(TurnActor.BRAIN, TurnKind.BRAIN_REPLY, {"text": "late"})
    handle.merge_context_once({"model": "x"})
    handle.amend_last(TurnKind.BRAIN_REPLY, {"shown": "y"})
    await recorder.drain()  # must not raise


async def test_consumer_crash_evicts_handle_from_registry() -> None:
    pool = MagicMock()
    pool.fetchval = AsyncMock(side_effect=[7, 0])  # find_or_create: dialog_id, max_seq
    # insert_turn raises a NON-_SWALLOWED error → the consumer task crashes.
    pool.execute = AsyncMock(side_effect=ValueError("bug in _apply"))
    recorder = DialogRecorder(BrainDialogsRepo(pool))
    meta = _meta(dialog_key=1)
    with structlog.testing.capture_logs() as logs:
        handle = await recorder.open(meta)
        assert recorder._open_by_key.get(meta.registry_key) is handle
        [task] = list(recorder._consumers)
        handle.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"p": "a"})
        await asyncio.gather(task, return_exceptions=True)  # let the consumer crash
        await asyncio.sleep(0)  # let the done-callback (call_soon) evict the handle
    assert meta.registry_key not in recorder._open_by_key  # evicted, not left live
    assert any(e["event"] == "dialog_capture_consumer_crashed" for e in logs)


async def test_concurrent_open_same_key_displaces_loser_no_orphan(
    test_pool: asyncpg.Pool,
) -> None:
    meta_a = _meta(dialog_key=99)  # same key…
    meta_b = _meta(dialog_key=99)  # …different flow_run_id (uuid4 differs)
    # Force BOTH opens past their pre-check before EITHER registers: caller #1
    # parks inside find_or_create; caller #2 runs its pre-check (sees nothing),
    # then releases #1. Whoever registers second must displace the first.
    recorder = DialogRecorder(_GatedRepo(test_pool))
    ha, hb = await asyncio.gather(recorder.open(meta_a), recorder.open(meta_b))
    registered = recorder._open_by_key[meta_a.registry_key]
    assert registered is ha or registered is hb  # exactly one wins the key
    loser = hb if registered is ha else ha
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT outcome FROM call_bot.brain_dialogs WHERE id = $1",
        loser.dialog_id,
    )
    assert row is not None and row["outcome"] == "cancelled"  # displaced, not orphaned


async def test_drain_flushes_and_reaps_abandoned_dialog(
    test_pool: asyncpg.Pool,
) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_meta())
    handle.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"p": "a"})  # never closed
    await recorder.drain()  # flushes the queued write, then cancels the idle consumer
    rows = await test_pool.fetch(
        "SELECT seq FROM call_bot.brain_dialog_turns WHERE dialog_id = $1",
        handle.dialog_id,
    )
    assert [r["seq"] for r in rows] == [1]  # the queued turn landed before cancel
    assert not recorder._consumers  # consumer reaped


async def test_amend_miss_warns(test_pool: asyncpg.Pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_meta())
    with structlog.testing.capture_logs() as logs:
        handle.amend_last(TurnKind.BRAIN_REPLY, {"shown": "x"})  # nothing yet
    assert any(e["event"] == "dialog_capture_amend_miss" for e in logs)
    assert handle._queue.qsize() == 0
    handle.close(DialogOutcome.CANCELLED)
    await recorder.drain()
