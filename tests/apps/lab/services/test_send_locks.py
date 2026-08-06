"""The shared per-send lock registry (`apps/lab/services/send_locks.py`).

Born at lab-dob Post-work: the registry moved out of `intake_batch` so the
queue poller's full-intake retry can queue behind a live burst flush of the
same send — the once-per-pack mix-up dedup is a read-then-write over the FSM
stash, and two unserialized writers could ask one send its question twice.
"""

import asyncio
from unittest.mock import AsyncMock

import pytest

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import QueueRow
from apps.lab.services import send_locks
from apps.lab.services.intake_queue_poller import _finish_retry
from apps.lab.services.send_locks import send_lock
from libs.core.timezone import now_tashkent
from tests.apps.lab.conftest import one_room


def test_lock_dict_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    # The per-send lock dict must not grow without bound: idle locks are
    # evicted at the cap; an in-flight (locked) entry is never split.
    monkeypatch.setattr(send_locks, "_MAX_TRACKED_SENDS", 4)
    for sid in range(1_000_000, 1_000_020):
        send_lock(sid)  # all idle (never acquired)
    assert len(send_locks._SEND_LOCKS) <= 4


async def test_the_poller_retry_queues_behind_a_held_send_lock() -> None:
    """Post-work reviewer finding: an UNLOCKED poller retry could interleave
    with a live burst flush of the same send — two mix-up questions for one
    pack, or a dropped stash entry. The retry must wait its turn."""
    row = QueueRow(
        id=1,
        send_id=1_100_500,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=None,
        attempts=0,
        category="transient",
        status="processing",
        next_attempt_at=now_tashkent(),
    )
    intake = AsyncMock()
    intake.intake_file.return_value = True
    cfg = LabConfig(lab_id=7, name="L", rooms=one_room(-100))

    lock = send_lock(row.send_id)
    await lock.acquire()
    try:
        task = asyncio.create_task(
            _finish_retry(AsyncMock(), intake, cfg, row, now=now_tashkent())
        )
        await asyncio.sleep(0)  # let the task start and park on the lock
        await asyncio.sleep(0)
        assert intake.intake_file.await_count == 0  # held lock = no interleave
    finally:
        lock.release()
    await asyncio.wait_for(task, timeout=5)
    assert intake.intake_file.await_count == 1
