"""LabRepository.closed_at — F2-34 доп: the closed card shows the terminal
event's timestamp, not the send date."""

import asyncpg
import pytest

from apps.lab.repositories.lab_repo import LabRepository

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def test_closed_at_returns_the_terminal_event_timestamp_for_no_show(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_no_show(sid, created_by=111)
    closed_at = await repo.closed_at(sid)
    assert closed_at is not None


async def test_closed_at_returns_the_terminal_event_timestamp_for_cancelled(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_cancelled(sid, reason="rescheduled", created_by=111)
    closed_at = await repo.closed_at(sid)
    assert closed_at is not None


async def test_closed_at_is_none_for_a_non_terminal_send(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    assert await repo.closed_at(sid) is None


async def test_came_at_returns_the_arrival_event_timestamp(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # fix-3 §4.10: from her arrival the card shows the day she CAME — derived
    # from the event `mark_came` already writes, so no column was added.
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_came(sid, created_by=111)
    assert await repo.came_at(sid) is not None


async def test_came_at_is_none_before_she_arrives(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    assert await repo.came_at(sid) is None
