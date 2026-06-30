"""LabRepository LAB2 intake — snapshot write/read, by_thread, queue CRUD (real PG)."""

import asyncpg
import pytest

from apps.lab.models.enums import LabEventType, LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_apply_to_snapshot_persists_snapshot_and_events(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    # Production seeds the initial snapshot at create (SendService.create_send);
    # apply_to_snapshot reads it under the row lock before mutating.
    await repo.set_snapshot(sid, build_initial_snapshot(LabProgram.DONOR, None))

    def mutate(snapshot):  # type: ignore[no-untyped-def]
        new = snapshot.model_copy(update={"passport_name": "X"})
        return new, [(LabEventType.ANALYSIS_SLOTTED, {"file_id": "f1"}, 99)]

    again = await repo.apply_to_snapshot(sid, mutate)
    assert again.passport_name == "X"
    persisted = await repo.read_snapshot(sid)
    assert persisted.passport_name == "X"
    assert await repo.has_event(sid, LabEventType.ANALYSIS_SLOTTED)


async def test_claim_due_returns_queued_row(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=20,
        category="transient",
    )
    rows = await repo.claim_due(now=now_tashkent(), limit=5)
    assert qid in {r.id for r in rows}


async def test_by_thread_finds_live_send(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_topic_thread(sid, 777, restored=False, created_by=1)
    found = await repo.by_thread(777)
    assert found is not None and found.id == sid


async def test_mark_done_removes_row_from_due(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=20,
        category="transient",
    )
    await repo.mark_done(qid)
    rows = await repo.claim_due(now=now_tashkent(), limit=5)
    assert qid not in {r.id for r in rows}
