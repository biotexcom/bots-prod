"""Per-send intake batching + serialization (item 12, fix-2a §4.12)."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from unittest.mock import AsyncMock

import pytest

from apps.lab.features.board import intake_batch
from apps.lab.features.board.render import force_uz
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.core.i18n import _lang_var
from libs.telegram.group_sender import GroupSender

GROUP_ID = -1001234567890
THREAD_ID = 9


@pytest.fixture(autouse=True)
def _reset_batcher_state() -> Iterator[None]:
    # Module-level batcher state is process-local — reset between tests.
    intake_batch._SEND_LOCKS.clear()
    intake_batch._SEND_SEQ.clear()
    intake_batch._ALBUMS.clear()
    intake_batch._BATCH_TASKS.clear()
    yield
    intake_batch._SEND_LOCKS.clear()
    intake_batch._SEND_SEQ.clear()
    intake_batch._ALBUMS.clear()
    intake_batch._BATCH_TASKS.clear()


def _submit(
    intake: LabIntakeService,
    sender: GroupSender,
    *,
    send_id: int = 5,
    file_id: str,
    media_group_id: str | None,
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
        source_message_id=100,
        operator_id=1,
        media_group_id=media_group_id,
    )


async def test_album_coalesces_to_one_ack(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake_batch, "_DEBOUNCE_S", 0)
    intake = AsyncMock(spec=LabIntakeService)
    sender = AsyncMock(spec=GroupSender)

    for fid in ("f1", "f2", "f3"):
        _submit(intake, sender, file_id=fid, media_group_id="g1")
    await intake_batch.drain_pending_batch_intake()

    # ONE batch ack for the whole album
    sender.send_message.assert_awaited_once()
    force_uz()
    assert sender.send_message.await_args.kwargs["text"] == BoardTemplates.batch_ack(3)
    # three intakes dispatched in arrival order, seq 0/1/2
    seqs = [c.kwargs["seq"] for c in intake.intake_file.await_args_list]
    files = [c.kwargs["file_id"] for c in intake.intake_file.await_args_list]
    assert seqs == [0, 1, 2]
    assert files == ["f1", "f2", "f3"]


async def test_single_file_no_batch_ack() -> None:
    intake = AsyncMock(spec=LabIntakeService)
    sender = AsyncMock(spec=GroupSender)

    _submit(intake, sender, file_id="f1", media_group_id=None)
    await intake_batch.drain_pending_batch_intake()

    sender.send_message.assert_not_awaited()  # no batch ack for a lone file
    intake.intake_file.assert_awaited_once()
    assert intake.intake_file.await_args.kwargs["seq"] == 0


async def test_per_send_lock_serializes() -> None:
    # Two concurrent drops for the same send must not interleave the read+reply —
    # the per-send lock holds each intake to completion before the next starts.
    order: list[tuple[str, int]] = []

    async def _rec(**kwargs: object) -> bool:
        seq = int(kwargs["seq"])  # type: ignore[call-overload]
        order.append(("start", seq))
        await asyncio.sleep(0)
        order.append(("end", seq))
        return True

    intake = AsyncMock(spec=LabIntakeService)
    intake.intake_file.side_effect = _rec
    sender = AsyncMock(spec=GroupSender)

    _submit(intake, sender, file_id="f1", media_group_id=None)
    _submit(intake, sender, file_id="f2", media_group_id=None)
    await intake_batch.drain_pending_batch_intake()

    # serial, not interleaved (an unlocked run would give start0,start1,end0,end1)
    assert order == [("start", 0), ("end", 0), ("start", 1), ("end", 1)]


def test_lock_dict_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    # The per-send lock/seq dicts must not grow without bound (T8 DoD): idle
    # locks are evicted at the cap.
    monkeypatch.setattr(intake_batch, "_MAX_TRACKED_SENDS", 4)
    for sid in range(20):
        intake_batch._lock(sid)  # all idle (never acquired)
        intake_batch._next_seq(sid)
    assert len(intake_batch._SEND_LOCKS) <= 4
    assert len(intake_batch._SEND_SEQ) <= 4


def test_batch_ack_uz_branch() -> None:
    _lang_var.set("uz")
    assert BoardTemplates.batch_ack(3) == (
        "📥 Fayllarni (3) qabul qilyapman, navbat bilan ko'raman…"
    )
    _lang_var.set("ru")
    assert BoardTemplates.batch_ack(3) == (
        "📥 Принимаю файлы (3), обрабатываю по очереди…"
    )
