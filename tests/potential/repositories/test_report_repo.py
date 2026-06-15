from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_active_pipeline_girl_in_window(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    from potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=111, pseudonym="Сабина")
    await make_contact(
        id=5001,
        assigned_to=111,
        status="hot",
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=UTC),
        name="Лола",
        source=None,
        program_type="surrogate",
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    ids = {r.id for r in rows}
    assert 5001 in ids
    row = next(r for r in rows if r.id == 5001)
    assert row.manager_name == "Сабина"
    assert row.assigned_to == 111


async def test_exited_in_window_girl_included(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    from potential.models.enums import EventType
    from potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=222, pseudonym="Айнура")
    # archived girl: status no longer hot/warm, but archived event is in window
    await make_contact(
        id=5002,
        assigned_to=222,
        status="archived",
        pipeline_added_at=datetime(2026, 5, 2, tzinfo=UTC),
        name="Малика",
    )
    await add_event(
        contact_id=5002,
        event_type=EventType.CONTACT_ARCHIVED,
        created_at=datetime(2026, 5, 10, tzinfo=UTC),
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5002 in {r.id for r in rows}


async def test_exited_outside_window_excluded(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    from potential.models.enums import EventType
    from potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=333, pseudonym="Нигора")
    await make_contact(
        id=5003,
        assigned_to=333,
        status="archived",
        pipeline_added_at=datetime(2026, 3, 1, tzinfo=UTC),
        name="Зухра",
    )
    await add_event(
        contact_id=5003,
        event_type=EventType.CONTACT_ARCHIVED,
        created_at=datetime(2026, 3, 10, tzinfo=UTC),
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5003 not in {r.id for r in rows}
