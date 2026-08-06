"""LabSendWatchmanService.run_sweep_once — F2-29 retry + F2-01 one-page-per-
stuck-row escalation (real PG, mirrors test_doctor_dispatch.py's sweep suite)."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import asyncpg
import pytest
from structlog.testing import capture_logs

from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services import lab_send_watchman
from apps.lab.services.lab_send_watchman import (
    LabSendWatchmanService,
    drain_pending_anchor_tasks,
)
from libs.core.timezone import now_tashkent

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

LAB_ID = 7


async def _seed_pending_send(pool: asyncpg.Pool, *, minutes_ago: int) -> int:
    """A send row with no board card, aged `minutes_ago` (created_at backdated)."""
    repo = LabRepository(pool)
    sid = await repo.create_send(lab_id=LAB_ID, program="donor", passport_file_id="p1")
    created_at = now_tashkent() - timedelta(minutes=minutes_ago)
    await pool.execute(
        "UPDATE call_bot.lab_sends SET created_at=$2 WHERE id=$1", sid, created_at
    )
    return sid


async def test_sweep_retries_a_pending_row_and_marks_it_posted(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    sid = await _seed_pending_send(db_pool, minutes_ago=3)
    repo = LabRepository(db_pool)

    async def _ensure_surface(send_id: int) -> None:
        await repo.set_board_message_id(send_id, 42)

    svc = LabSendWatchmanService(repo, _ensure_surface)

    posted = await svc.run_sweep_once()

    assert posted == 1
    send = await repo.get(sid)
    assert send is not None and send.board_message_id == 42


async def test_sweep_skips_rows_inside_the_in_flight_window(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    await _seed_pending_send(db_pool, minutes_ago=1)
    repo = LabRepository(db_pool)
    ensure_surface = AsyncMock()
    svc = LabSendWatchmanService(repo, ensure_surface)

    posted = await svc.run_sweep_once()

    assert posted == 0  # < 2 min → the inline attempt still owns it
    ensure_surface.assert_not_awaited()


async def test_sweep_pages_once_after_ten_minutes_stuck(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    sid = await _seed_pending_send(db_pool, minutes_ago=15)
    repo = LabRepository(db_pool)
    ensure_surface = AsyncMock()  # a no-op retry — the row stays stuck

    svc = LabSendWatchmanService(repo, ensure_surface)
    with capture_logs() as logs:
        posted = await svc.run_sweep_once()

    assert posted == 0
    stuck = [e for e in logs if e["event"] == "lab_send_surface_stuck"]
    assert len(stuck) == 1
    assert stuck[0]["send_id"] == sid
    assert stuck[0]["log_level"] == "error"


async def test_sweep_does_not_repage_an_already_paged_row(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    await _seed_pending_send(db_pool, minutes_ago=15)
    repo = LabRepository(db_pool)
    ensure_surface = AsyncMock()
    svc = LabSendWatchmanService(repo, ensure_surface)

    await svc.run_sweep_once()  # 0 -> 1: pages at ERROR
    with capture_logs() as logs:
        await svc.run_sweep_once()  # repeat: same reason -> INFO, no re-page

    stuck = [e for e in logs if e["event"] == "lab_send_surface_stuck"]
    assert len(stuck) == 1
    assert stuck[0]["log_level"] == "info"


async def test_sweep_repages_after_the_row_recovers_then_sticks_again(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    sid = await _seed_pending_send(db_pool, minutes_ago=15)
    repo = LabRepository(db_pool)
    ensure_surface = AsyncMock()  # never actually posts

    svc = LabSendWatchmanService(repo, ensure_surface)
    with capture_logs() as logs:
        await svc.run_sweep_once()
    assert any(e["event"] == "lab_send_surface_stuck" for e in logs)

    # the row recovers out of band (e.g. a manual admin retry) — it drops out
    # of the pending set, and the re-arm sweep forgets its page.
    await repo.set_board_message_id(sid, 99)
    await svc.run_sweep_once()

    # a fresh stuck row must page again (0 -> 1), not be suppressed by stale
    # `_pages` state left over from the recovered row.
    await _seed_pending_send(db_pool, minutes_ago=15)
    with capture_logs() as logs:
        await svc.run_sweep_once()

    fresh_stuck = [
        e
        for e in logs
        if e["event"] == "lab_send_surface_stuck" and e["log_level"] == "error"
    ]
    assert len(fresh_stuck) == 1


async def test_sweep_item_failure_logs_the_error_content(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # An unexpected per-row failure must reach the error topic WITH its message
    # and traceback (the doctor_dispatch _page_row exc contract) — a bare class
    # name is undebuggable six months later.
    await _seed_pending_send(db_pool, minutes_ago=3)
    repo = LabRepository(db_pool)

    async def _boom(send_id: int) -> None:
        raise ValueError("boom")

    svc = LabSendWatchmanService(repo, _boom)

    with capture_logs() as logs:
        posted = await svc.run_sweep_once()

    assert posted == 0
    ev = next(e for e in logs if e["event"] == "lab_send_surface_sweep_item_failed")
    assert ev["error"] == "boom"
    assert ev["log_level"] == "error"


async def test_anchor_sweep_isolates_a_failing_row(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """Post-work (test-analyzer gap 6): one row's anchor failure must page and
    move on — the twin of the board-card sweep's per-row isolation. Without
    the catch, a single poisoned row starves every later anchor each tick."""
    sid1 = await _seed_pending_send(db_pool, minutes_ago=3)
    sid2 = await _seed_pending_send(db_pool, minutes_ago=3)
    repo = LabRepository(db_pool)
    for sid in (sid1, sid2):
        await repo.set_board_message_id(sid, 42)  # board half: already posted
        await repo.set_topic_thread(sid, 700 + sid, restored=False, created_by=1)

    anchored: list[int] = []

    async def _ensure_anchor(send_id: int) -> None:
        if send_id == sid1:
            raise ValueError("anchor boom")
        anchored.append(send_id)

    async def _no_surface(send_id: int) -> None:
        raise AssertionError("surface sweep must not run — boards are posted")

    svc = LabSendWatchmanService(repo, _no_surface, ensure_anchor=_ensure_anchor)

    with capture_logs() as logs:
        await svc.run_sweep_once()

    assert anchored == [sid2]  # the healthy row still got its anchor
    ev = next(e for e in logs if e["event"] == "lab_topic_anchor_sweep_item_failed")
    assert ev["error"] == "anchor boom"
    assert ev["log_level"] == "error"


async def test_a_leftover_task_from_a_dead_loop_never_breaks_the_next_drain() -> None:
    """`drain_pending_anchor_tasks` is TEARDOWN, so it must survive the mess it
    is cleaning up.

    `_ANCHOR_TASKS` is module-level and therefore shared by every test on an
    xdist worker. A test that opens a topic and does NOT drain leaves its anchor
    task pending; its loop then closes, and the NEXT test that drains used to die
    with «The future belongs to a different loop» — an order-dependent flake that
    surfaced whenever a new test file reshuffled the xdist split (observed live
    2026-08-06 during T8, on four `test_board_service` cases at once).
    """
    dead = asyncio.new_event_loop()

    async def _never() -> None:  # pragma: no cover — never scheduled
        await asyncio.sleep(3600)

    stale = dead.create_task(_never())
    lab_send_watchman._ANCHOR_TASKS.add(stale)
    try:
        await drain_pending_anchor_tasks()  # must not raise
        assert stale not in lab_send_watchman._ANCHOR_TASKS  # and it is dropped
    finally:
        lab_send_watchman._ANCHOR_TASKS.discard(stale)
        stale.cancel()
        dead.close()
