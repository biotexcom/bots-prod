"""DialogRecorder + DialogHandle: synchronous seq, FIFO fire-and-forget writes,
drop-on-failure, drain, registry reuse/displace, restart re-attach. Real worker
DB for the write-through cases; a MagicMock pool for the swallow-failure case."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import asyncpg
import pytest
import structlog

from libs.llm.capture.model import DialogMeta, DialogOutcome, TurnActor, TurnKind
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo
from libs.models.enums import Surface

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _meta(**over: object) -> DialogMeta:
    base: dict[str, object] = {
        "surface": Surface.QA,
        "party": "manager",
        "flow_run_id": f"f-{uuid4()}",
        "initiator_id": 1,
    }
    base.update(over)
    return DialogMeta(**base)  # type: ignore[arg-type]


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
    recorder.close_for(Surface.QA, 999, DialogOutcome.CANCELLED)  # no raise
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


async def test_amend_miss_warns(test_pool: asyncpg.Pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(test_pool))
    handle = await recorder.open(_meta())
    with structlog.testing.capture_logs() as logs:
        handle.amend_last(TurnKind.BRAIN_REPLY, {"shown": "x"})  # nothing yet
    assert any(e["event"] == "dialog_capture_amend_miss" for e in logs)
    assert handle._queue.qsize() == 0
    handle.close(DialogOutcome.CANCELLED)
    await recorder.drain()
