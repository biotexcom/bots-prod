"""LabRepository LAB2 intake — snapshot write/read, by_thread, queue CRUD (real PG)."""

from datetime import timedelta

import asyncpg
import pytest

from apps.lab.models.enums import LabEventType, LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent

pytestmark = [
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


async def test_enqueue_source_message_id_round_trips_through_claim(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # f8c row 24: the file's message id is persisted at enqueue so the poller can
    # anchor the outcome reply after a restart. NULL (legacy) rows are tolerated.
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=None,
        category="transient",
        source_message_id=4242,
    )
    (row,) = [r for r in await repo.claim_due(now=now_tashkent()) if r.id == qid]
    assert row.source_message_id == 4242


async def test_enqueue_defaults_source_message_id_to_null(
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
        reply_message_id=None,
        category="transient",
    )
    (row,) = [r for r in await repo.claim_due(now=now_tashkent()) if r.id == qid]
    assert row.source_message_id is None


async def test_processing_row_invisible_until_deadline(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # §4.11б J1: an attempt-0 row born 'processing' with a 900 s deadline is
    # INVISIBLE to the poller until its deadline (a live in-flight run), then
    # reclaimable (a crashed one) — carrying its status through claim_due.
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=7,
        reply_message_id=None,
        category="transient",
        next_attempt_at=now_tashkent() + timedelta(seconds=900),
        status="processing",
    )
    assert await repo.claim_due(now=now_tashkent() + timedelta(seconds=300)) == []
    rows = await repo.claim_due(now=now_tashkent() + timedelta(seconds=901))
    assert [r.id for r in rows] == [qid] and rows[0].status == "processing"


async def test_redue_flips_processing_to_queued(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # §4.11б J1: redue re-arms a born-'processing' row back to 'queued'.
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=7,
        reply_message_id=None,
        category="transient",
        next_attempt_at=now_tashkent() + timedelta(seconds=900),
        status="processing",
    )
    await repo.redue(qid, next_attempt_at=now_tashkent(), category="transient")
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=1))
    assert row.status == "queued"


async def test_manager_pseudonym_joins_send_to_manager(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    from tests.conftest import create_test_contact_pg, create_test_manager_pg

    await create_test_manager_pg(db_pool, telegram_id=99001, pseudonym="Aynura")
    contact = await create_test_contact_pg(db_pool, name="Girl")
    await db_pool.execute(
        "UPDATE call_bot.contacts SET assigned_to=$2 WHERE id=$1", contact.id, 99001
    )
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p", contact_id=contact.id
    )
    assert await repo.manager_pseudonym(sid) == "Aynura"
    # a send with no linked contact → None (title drops the (Manager) part)
    sid2 = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    assert await repo.manager_pseudonym(sid2) is None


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


async def test_enqueue_accepts_null_reply_and_future_due(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=7, program=LabProgram.DONOR, passport_file_id="p"
    )
    due = now_tashkent() + timedelta(seconds=300)
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=None,
        category="transient",
        next_attempt_at=due,
    )
    # not due yet
    assert qid not in {r.id for r in await repo.claim_due(now=now_tashkent())}
    rows = await repo.claim_due(now=due + timedelta(seconds=1))
    row = next(r for r in rows if r.id == qid)
    assert row.reply_message_id is None


async def test_set_queue_reply_fills_the_anchor(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=7, program=LabProgram.DONOR, passport_file_id="p"
    )
    due = now_tashkent() + timedelta(seconds=300)
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=None,
        category="transient",
        next_attempt_at=due,
    )
    await repo.set_queue_reply(qid, 555)
    row = next(
        r for r in await repo.claim_due(now=due + timedelta(seconds=1)) if r.id == qid
    )
    assert row.reply_message_id == 555


async def test_redue_moves_due_and_category(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=7, program=LabProgram.DONOR, passport_file_id="p"
    )
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=None,
        category="transient",
    )
    later = now_tashkent() + timedelta(seconds=3600)
    await repo.redue(qid, next_attempt_at=later, category="credit_limit")
    assert qid not in {r.id for r in await repo.claim_due(now=now_tashkent())}
    row = next(
        r for r in await repo.claim_due(now=later + timedelta(seconds=1)) if r.id == qid
    )
    assert row.category == "credit_limit"


async def test_refresh_processing_deadline_cas(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # Flush-side CAS for arrival-time journaling: re-arms an unclaimed
    # attempt-0 'processing' row; returns False once the poller bumped it.
    repo = LabRepository(db_pool)
    sid = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=7,
        reply_message_id=None,
        category="transient",
        next_attempt_at=now_tashkent() + timedelta(seconds=1),
        status="processing",
    )
    later = now_tashkent() + timedelta(seconds=900)
    assert await repo.refresh_processing_deadline(qid, next_attempt_at=later) is True
    # deadline re-armed: invisible to the poller before `later`
    assert qid not in {r.id for r in await repo.claim_due(now=now_tashkent())}
    # the poller reclaims the row → the CAS must fail from now on
    await repo.bump_attempt(qid, now_tashkent())
    assert await repo.refresh_processing_deadline(qid, next_attempt_at=later) is False
