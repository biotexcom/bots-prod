"""Per-send burst collector (item 12, fix-2a §4.12; f8c row 24/25 — anchors
removed: the collector posts NOTHING, one shared quiet window = the conductor's
3 s, and the single outcome reply is posted by the intake service, not here)."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from unittest.mock import AsyncMock

import pytest
import structlog.testing

from apps.lab.features.board import intake_batch
from apps.lab.services import send_locks
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.flows.topic_turns import QUIET_WINDOW_S
from libs.telegram.group_sender import GroupSender

GROUP_ID = -1001234567890
THREAD_ID = 9

# Captured at import — BEFORE the autouse fixture patches the module attribute to
# 0 for speed — so the constant test can read the module's REAL window binding.
_WINDOW_AT_IMPORT = intake_batch._QUIET_WINDOW_S


@pytest.fixture(autouse=True)
def _fast_quiet_window(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Collector state is process-local — reset between tests; no real sleeps.
    monkeypatch.setattr(intake_batch, "_QUIET_WINDOW_S", 0)
    for store in (
        send_locks._SEND_LOCKS,
        intake_batch._BURSTS,
        intake_batch._BATCH_TASKS,
    ):
        store.clear()
    yield
    for store in (
        send_locks._SEND_LOCKS,
        intake_batch._BURSTS,
        intake_batch._BATCH_TASKS,
    ):
        store.clear()


def _sender() -> AsyncMock:
    return AsyncMock(spec=GroupSender)


def _intake() -> AsyncMock:
    # journal-at-arrival: every drop gets a queue row id; the flush CAS succeeds.
    intake = AsyncMock(spec=LabIntakeService)
    intake.journal_drop.side_effect = range(501, 599)
    intake.claim_buffered.return_value = True
    return intake


async def _submit(
    intake: LabIntakeService,
    sender: GroupSender,
    *,
    send_id: int = 5,
    file_id: str,
    source_message_id: int = 100,
) -> None:
    await intake_batch.submit_file(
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


def test_quiet_window_is_the_conductor_constant() -> None:
    # f8c row 25: the collector's window IS the conductor's one shared 3 s window
    # (was a private 1.5 s). Checked against the import-time binding, not the
    # fixture-patched runtime value.
    assert _WINDOW_AT_IMPORT == QUIET_WINDOW_S == 3.0


async def test_burst_posts_nothing_and_processes_in_order() -> None:
    # f8c row 24: the collector no longer anchors anything. A pack (grouped or
    # not) is buffered out the quiet window, then processed strictly in arrival
    # order — with NO reply_message_id and NO seq (the outcome reply is the
    # service's job now).
    intake = _intake()
    sender = _sender()

    for i, fid in enumerate(("f1", "f2", "f3")):
        await _submit(intake, sender, file_id=fid, source_message_id=101 + i)
    await intake_batch.drain_pending_batch_intake()

    sender.send_message.assert_not_awaited()  # the collector posts nothing
    runs = intake.intake_file.await_args_list
    assert [c.kwargs["file_id"] for c in runs] == ["f1", "f2", "f3"]
    for c in runs:
        assert "reply_message_id" not in c.kwargs
        assert "seq" not in c.kwargs
    assert [c.kwargs["source_message_id"] for c in runs] == [101, 102, 103]


async def test_single_file_is_a_burst_of_one() -> None:
    intake = _intake()
    sender = _sender()

    await _submit(intake, sender, file_id="f1")
    await intake_batch.drain_pending_batch_intake()

    sender.send_message.assert_not_awaited()
    intake.intake_file.assert_awaited_once()
    assert "reply_message_id" not in intake.intake_file.await_args.kwargs


async def test_submit_journals_before_buffering() -> None:
    # Restart-safety (owner 2026-07-08): the queue row is born AT ARRIVAL —
    # before the drop enters the in-memory buffer — so a restart during the
    # quiet window loses nothing (the poller reclaims the row).
    intake = _intake()
    sender = _sender()

    await _submit(intake, sender, file_id="f1")  # no drain — window still open

    intake.journal_drop.assert_awaited_once_with(
        send_id=5,
        file_id="f1",
        file_kind="photo",
        thread_id=THREAD_ID,
        source_message_id=100,
    )
    assert intake_batch._BURSTS  # buffered AFTER the journal write
    await intake_batch.drain_pending_batch_intake()
    # the flush hands the arrival-time row to intake_file — no second journal
    assert intake.intake_file.await_args.kwargs["queue_row_id"] == 501


async def test_flush_skips_file_reclaimed_by_poller() -> None:
    # A pack buffered/processed past the crash deadline: the poller reclaimed
    # file 2's row. The flush's CAS fails for it → skipped (the poller owns it;
    # never two runs of one file); its siblings process normally.
    intake = _intake()
    intake.claim_buffered.side_effect = [True, False, True]
    sender = _sender()

    for i, fid in enumerate(("f1", "f2", "f3")):
        await _submit(intake, sender, file_id=fid, source_message_id=101 + i)
    await intake_batch.drain_pending_batch_intake()

    runs = intake.intake_file.await_args_list
    assert [c.kwargs["file_id"] for c in runs] == ["f1", "f3"]  # f2 → poller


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

    intake = _intake()
    intake.intake_file.side_effect = _rec
    sender = _sender()

    await _submit(intake, sender, file_id="f1")
    await _submit(intake, sender, file_id="f2")
    await intake_batch.drain_pending_batch_intake()

    assert order == [("start", "f1"), ("end", "f1"), ("start", "f2"), ("end", "f2")]


async def test_quiet_window_restarts_per_arrival_and_processes_one_pack(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Pack completeness = the window RESTARTS on every arrival: files landing
    # DURING the wait join the same pack (never split) and process in arrival
    # order. Deterministic — the fake sleep injects the next arrival instead of
    # waiting.
    intake = _intake()
    sender = _sender()

    async def _process(**kwargs: object) -> bool:
        return True

    intake.intake_file.side_effect = _process

    late = iter(("f2", "f3"))

    async def _sleep_injects_arrival(_delay: float) -> None:
        fid = next(late, None)
        if fid is not None:  # a new file lands mid-window → the window restarts
            await _submit(
                intake, sender, file_id=fid, source_message_id=int(fid[1]) + 100
            )

    # intake_batch awaits the module-global asyncio.sleep — patch it there.
    monkeypatch.setattr(asyncio, "sleep", _sleep_injects_arrival)

    await _submit(intake, sender, file_id="f1", source_message_id=101)
    await intake_batch.drain_pending_batch_intake()

    # ONE pack of three, processed in arrival order; nothing posted.
    runs = intake.intake_file.await_args_list
    assert [c.kwargs["file_id"] for c in runs] == ["f1", "f2", "f3"]
    sender.send_message.assert_not_awaited()


async def test_drop_during_processing_starts_new_pack_and_is_never_lost() -> None:
    # The open-pack buffer is closed BEFORE processing starts — a file dropped
    # while an earlier pack is still being read starts a NEW pack (queued behind
    # the per-send lock) instead of joining a list already being iterated.
    intake = _intake()
    sender = _sender()
    dropped = False

    async def _drop_mid_processing(**kwargs: object) -> bool:
        nonlocal dropped
        if not dropped:
            dropped = True
            await _submit(intake, sender, file_id="f2", source_message_id=102)
        return True

    intake.intake_file.side_effect = _drop_mid_processing

    await _submit(intake, sender, file_id="f1", source_message_id=101)
    await intake_batch.drain_pending_batch_intake()

    runs = intake.intake_file.await_args_list
    assert [c.kwargs["file_id"] for c in runs] == ["f1", "f2"]  # f2 never lost
    assert not intake_batch._BURSTS  # no orphaned open pack


# ---- lab-dob-cross-check: the disarmed re-submit --------------------------


def _resubmit(intake: LabIntakeService, files: list[tuple[str, str]]) -> None:
    intake_batch.resubmit_disarmed(
        intake,
        send_id=5,
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=1,
        files=files,  # type: ignore[arg-type]
    )


async def test_resubmit_disarmed_runs_each_file_with_the_belt_off() -> None:
    """A SECOND entry into this same collector — a human's word, not a new
    arrival — so it inherits the per-send lock, the supervised task set and the
    E2E drain for free."""
    intake = AsyncMock(spec=LabIntakeService)

    _resubmit(intake, [("f1", "photo"), ("f2", "document")])
    await intake_batch.drain_pending_batch_intake()

    runs = intake.intake_file.await_args_list
    assert [c.kwargs["file_id"] for c in runs] == ["f1", "f2"]
    assert all(c.kwargs["disarm_sibling_belt"] is True for c in runs)
    # MIME_BY_KIND, imported not copied — `document` is a PDF, never
    # octet-stream (which would force every retried PDF off the native reader).
    assert [c.kwargs["mime"] for c in runs] == ["image/jpeg", "application/pdf"]
    # A re-run is not an arrival: there is no message to anchor to.
    assert all(c.kwargs["source_message_id"] is None for c in runs)


async def test_a_failed_resubmit_task_logs_its_send_and_files() -> None:
    """Post-work reviewer finding: the failure log used to carry only
    `error=str(exc)` — a topic reader could not tell WHICH forms were in
    flight and need re-asking."""
    intake = AsyncMock(spec=LabIntakeService)
    intake.intake_file.side_effect = RuntimeError("boom")

    with structlog.testing.capture_logs() as logs:
        _resubmit(intake, [("fX", "photo")])
        await intake_batch.drain_pending_batch_intake()

    ev = next(e for e in logs if e["event"] == "lab_intake_batch_task_failed")
    assert "send=" in ev["context"]
    assert "fX" in ev["context"]


async def test_resubmit_disarmed_serializes_against_a_pack_on_the_same_send(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    intake = AsyncMock(spec=LabIntakeService)
    sender = AsyncMock(spec=GroupSender)
    intake.claim_buffered.return_value = True
    intake.journal_drop.return_value = 1
    order: list[str] = []
    running = asyncio.Event()
    release = asyncio.Event()

    async def _slow(**kwargs: object) -> bool:
        order.append(str(kwargs["file_id"]))
        if kwargs["file_id"] == "pack":
            running.set()
            await release.wait()
        return True

    intake.intake_file.side_effect = _slow

    await _submit(intake, sender, file_id="pack")
    await running.wait()
    _resubmit(intake, [("rerun", "photo")])
    await asyncio.sleep(0)
    assert order == ["pack"]  # the re-run is BEHIND the lock, not racing it
    release.set()
    await intake_batch.drain_pending_batch_intake()

    assert order == ["pack", "rerun"]
