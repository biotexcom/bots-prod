"""LabRepository — sends/events CRUD, overdue query, sweep writeback (real PG)."""

from datetime import timedelta

import asyncpg
import pytest

from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_create_send_writes_announced_event(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="surrogate", passport_file_id="p1")
    send = await repo.get(sid)
    assert send is not None
    assert send.status is LabSendStatus.ANNOUNCED
    types = [
        r["event_type"]
        for r in await db_pool.fetch(
            "SELECT event_type FROM call_bot.lab_events WHERE send_id=$1", sid
        )
    ]
    assert types == ["announced"]


async def test_mark_came_flips_status_and_writes_event(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_came(sid, created_by=111)
    send = await repo.get(sid)
    assert send is not None and send.status is LabSendStatus.ARRIVED
    types = await db_pool.fetch(
        "SELECT event_type FROM call_bot.lab_events WHERE send_id=$1 ORDER BY id", sid
    )
    assert [r["event_type"] for r in types] == ["announced", "came"]


async def test_mark_no_show_flips_status_and_writes_event(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_no_show(sid, created_by=111)
    send = await repo.get(sid)
    assert send is not None and send.status is LabSendStatus.NO_SHOW


async def test_set_topic_thread_writes_topic_created(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.set_topic_thread(sid, 55, restored=False, created_by=111)
    send = await repo.get(sid)
    assert send is not None and send.topic_thread_id == 55
    last = await db_pool.fetchval(
        "SELECT event_type FROM call_bot.lab_events WHERE send_id=$1 "
        "ORDER BY id DESC LIMIT 1",
        sid,
    )
    assert last == "topic_created"


async def test_passport_files_returns_passport_ref(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="pX")
    files = await repo.passport_files(sid)
    assert len(files) == 1
    assert files[0].file_id == "pX"
    assert files[0].kind == "photo"


async def test_overdue_and_sweep_writeback_idempotent(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_came(sid, created_by=111)
    await repo.set_topic_thread(sid, 55, restored=False, created_by=111)
    # force idle (25h old)
    await db_pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$2 WHERE id=$1",
        sid,
        now_tashkent() - timedelta(hours=25),
    )
    cutoff = now_tashkent() - timedelta(hours=24)
    ceiling = now_tashkent() - timedelta(hours=48)
    overdue = await repo.overdue_topics(cutoff, ceiling)
    assert [r.id for r in overdue] == [sid]
    assert overdue[0].lab_id == 7
    assert overdue[0].topic_thread_id == 55
    assert overdue[0].last_activity_at is not None

    await repo.mark_topic_swept(sid)
    assert await repo.overdue_topics(cutoff, ceiling) == []
    send = await repo.get(sid)
    assert send is not None and send.topic_thread_id is None
    last = await db_pool.fetchval(
        "SELECT event_type FROM call_bot.lab_events WHERE send_id=$1 "
        "ORDER BY id DESC LIMIT 1",
        sid,
    )
    assert last == "topic_deleted"


async def test_overdue_excludes_a_send_without_a_thread_but_now_sees_no_show(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """lab-one §4.1: the `status <> 'no_show'` exclusion is GONE. It was only
    correct while `mark_no_show` deleted the topic on the spot; now the topic
    keeps its 🔴 tail and this sweeper is what eventually removes it."""
    repo = LabRepository(db_pool)
    # no thread → still excluded
    s1 = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_came(s1, created_by=1)
    # no_show WITH a thread → now a candidate
    s2 = await repo.create_send(lab_id=7, program="donor", passport_file_id="p2")
    await repo.set_topic_thread(s2, 60, restored=False, created_by=1)
    await repo.mark_no_show(s2, created_by=1)
    await db_pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$1",
        now_tashkent() - timedelta(hours=30),
    )
    cutoff = now_tashkent() - timedelta(hours=24)
    ceiling = now_tashkent() - timedelta(hours=48)
    assert [r.id for r in await repo.overdue_topics(cutoff, ceiling)] == [s2]


async def test_overdue_returns_a_chatty_but_long_closed_round(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """The ceiling arm's whole reason to exist: closed 49h ago, spoken to an
    hour ago. The quiet cutoff alone would never return this row, so the 48h
    hygiene ceiling could never fire (Clarify C12)."""
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.set_topic_thread(sid, 61, restored=False, created_by=1)
    await repo.mark_cancelled(sid, reason="closed_by_manager", created_by=1)
    await db_pool.execute(
        "UPDATE call_bot.lab_events SET created_at=$2 "
        "WHERE send_id=$1 AND event_type='cancelled'",
        sid,
        now_tashkent() - timedelta(hours=49),
    )
    await db_pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$2 WHERE id=$1",
        sid,
        now_tashkent() - timedelta(hours=1),
    )
    quiet = now_tashkent() - timedelta(hours=5)
    ceiling = now_tashkent() - timedelta(hours=48)
    assert [r.id for r in await repo.overdue_topics(quiet, ceiling)] == [sid]


async def test_set_board_expanded_persists(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.set_snapshot(sid, build_initial_snapshot(LabProgram.DONOR, None))
    await repo.set_board_expanded(sid, True)
    snap = await repo.read_snapshot(sid)
    assert snap.board_expanded is True


async def test_pending_surface_sends_returns_board_message_id_null_rows(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    stuck_id = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    posted_id = await repo.create_send(lab_id=7, program="donor", passport_file_id="p2")
    await repo.set_board_message_id(posted_id, 99)  # posted — must NOT appear
    # cutoff in the FUTURE — a fresh row's created_at is always <= it (mirrors
    # the watchman's own usage: cutoff = now - in_flight_window, i.e. "created
    # before the window", not "created within the last day").
    rows = await repo.pending_surface_sends(now_tashkent() + timedelta(days=1))
    assert [r.id for r in rows] == [stuck_id]


async def test_closing_event_at_returns_the_newest_closing_event(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """lab-one §4.1: the 48h hygiene ceiling counts from the round's close, and
    a round closes three ways — collected, cancelled or no_show."""
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_no_show(sid, created_by=111)
    older = await repo.closing_event_at(sid)
    assert older is not None
    await repo.mark_cancelled(sid, reason="closed_by_manager", created_by=111)
    newest = await repo.closing_event_at(sid)
    assert newest is not None
    assert newest >= older


async def test_closing_event_at_is_none_while_the_round_is_open(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_came(sid, created_by=111)
    assert await repo.closing_event_at(sid) is None


async def test_closing_event_at_sees_collected_which_closed_at_does_not(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """The two readers are deliberately different sets: `closed_at` is the CARD
    header's «closed without collection» day, `closing_event_at` is the deletion
    clock's «the round is over, whichever way» instant."""
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await db_pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload, created_by) "
        "VALUES ($1, 'collected', '{}'::jsonb, 111)",
        sid,
    )
    assert await repo.closing_event_at(sid) is not None
    assert await repo.closed_at(sid) is None
