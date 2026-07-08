"""Per-send burst collector (item 12, fix-2a §4.12; reworked per owner decision
2026-07-08): wait out the pack (quiet window) → ONE anchor reply under EACH
file → process strictly in arrival order. No batch header, no «received»."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest

from apps.lab.features.board import intake_batch
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.core.i18n import _lang_var
from libs.telegram.group_sender import GroupSender

GROUP_ID = -1001234567890
THREAD_ID = 9


@pytest.fixture(autouse=True)
def _fast_quiet_window(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Collector state is process-local — reset between tests; no real sleeps.
    monkeypatch.setattr(intake_batch, "_QUIET_WINDOW_S", 0)
    for store in (
        intake_batch._SEND_LOCKS,
        intake_batch._SEND_SEQ,
        intake_batch._BURSTS,
        intake_batch._BATCH_TASKS,
    ):
        store.clear()
    yield
    for store in (
        intake_batch._SEND_LOCKS,
        intake_batch._SEND_SEQ,
        intake_batch._BURSTS,
        intake_batch._BATCH_TASKS,
    ):
        store.clear()


def _sender(*message_ids: int) -> AsyncMock:
    sender = AsyncMock(spec=GroupSender)
    sender.send_message.side_effect = [MagicMock(message_id=m) for m in message_ids]
    return sender


def _submit(
    intake: LabIntakeService,
    sender: GroupSender,
    *,
    send_id: int = 5,
    file_id: str,
    source_message_id: int = 100,
) -> None:
    intake_batch.submit_file(
        intake,
        sender,
        send_id=send_id,
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        file_id=file_id,
        file_kind="photo",
        mime="image/jpeg",
        source_message_id=source_message_id,
        operator_id=1,
    )


async def test_burst_anchors_every_file_then_processes_in_order() -> None:
    # A pack (grouped or not — both arrive as separate messages) is answered only
    # AFTER the quiet window: one ⏳ anchor reply under EACH file, in arrival
    # order, then the files process strictly sequentially with those anchors.
    intake = AsyncMock(spec=LabIntakeService)
    sender = _sender(201, 202, 203)

    for i, fid in enumerate(("f1", "f2", "f3")):
        _submit(intake, sender, file_id=fid, source_message_id=101 + i)
    await intake_batch.drain_pending_batch_intake()

    # anchors: one reply per file, anchored on ITS message, in order — no header
    anchor_calls = sender.send_message.await_args_list
    assert [c.kwargs["reply_parameters"].message_id for c in anchor_calls] == [
        101,
        102,
        103,
    ]
    _lang_var.set("uz")
    for c in anchor_calls:
        assert c.kwargs["text"][0] in "⏳🕐"  # waiting-family frame, never «received»
    # processing: sequential, arrival order, each with ITS anchor + rotating seq
    runs = intake.intake_file.await_args_list
    assert [c.kwargs["file_id"] for c in runs] == ["f1", "f2", "f3"]
    assert [c.kwargs["reply_message_id"] for c in runs] == [201, 202, 203]
    assert [c.kwargs["seq"] for c in runs] == [0, 1, 2]


async def test_single_file_is_a_burst_of_one() -> None:
    intake = AsyncMock(spec=LabIntakeService)
    sender = _sender(201)

    _submit(intake, sender, file_id="f1")
    await intake_batch.drain_pending_batch_intake()

    sender.send_message.assert_awaited_once()  # its anchor — nothing else
    intake.intake_file.assert_awaited_once()
    assert intake.intake_file.await_args.kwargs["reply_message_id"] == 201


async def test_anchor_failure_degrades_to_none() -> None:
    # A failed anchor post never loses the file — intake_file gets None and
    # self-heals by posting its own reply.
    intake = AsyncMock(spec=LabIntakeService)
    sender = AsyncMock(spec=GroupSender)
    sender.send_message.side_effect = TelegramBadRequest(
        method=MagicMock(), message="thread closed"
    )

    _submit(intake, sender, file_id="f1")
    await intake_batch.drain_pending_batch_intake()

    intake.intake_file.assert_awaited_once()
    assert intake.intake_file.await_args.kwargs["reply_message_id"] is None


async def test_files_never_interleave() -> None:
    # The slow read of file 1 fully completes before file 2 starts (the burst
    # processes under the per-send lock, one at a time).
    order: list[tuple[str, str]] = []

    async def _rec(**kwargs: object) -> bool:
        fid = str(kwargs["file_id"])
        order.append(("start", fid))
        await asyncio.sleep(0)
        order.append(("end", fid))
        return True

    intake = AsyncMock(spec=LabIntakeService)
    intake.intake_file.side_effect = _rec
    sender = _sender(201, 202)

    _submit(intake, sender, file_id="f1")
    _submit(intake, sender, file_id="f2")
    await intake_batch.drain_pending_batch_intake()

    assert order == [("start", "f1"), ("end", "f1"), ("start", "f2"), ("end", "f2")]


def test_lock_dict_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    # The per-send lock/seq dicts must not grow without bound (T8 DoD): idle
    # locks are evicted at the cap.
    monkeypatch.setattr(intake_batch, "_MAX_TRACKED_SENDS", 4)
    for sid in range(20):
        intake_batch._lock(sid)  # all idle (never acquired)
        intake_batch._next_seq(sid)
    assert len(intake_batch._SEND_LOCKS) <= 4
    assert len(intake_batch._SEND_SEQ) <= 4


def test_no_received_wording_anywhere() -> None:
    # Owner 2026-07-08: the «📥 Получил» frame is gone — the ladder pools carry
    # only waiting / reading / crosscheck.
    assert "received" not in intake_batch.__dict__.get("_LADDER_POOLS", {})
    from apps.lab.features.board.templates import _LADDER_POOLS

    assert set(_LADDER_POOLS) == {"waiting", "reading", "crosscheck"}
    _lang_var.set("ru")
    with pytest.raises(KeyError):
        BoardTemplates.ladder_stage("received")  # type: ignore[arg-type]
