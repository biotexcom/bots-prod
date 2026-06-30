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
    from apps.potential.repositories.report_repo import ReportContactsRepository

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
    from apps.potential.models.enums import EventType
    from apps.potential.repositories.report_repo import ReportContactsRepository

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


async def test_archived_girl_recovered_from_trash(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_trash_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    # The real archive path: she is GONE from `contacts`, living only in
    # `contacts_trash`. Her ADDED + archive events survive (no FK), so the report
    # must rebuild her from the trash and attribute her to who archived her.
    from apps.potential.models.enums import EventType
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=666, pseudonym="Архиватор")
    await make_trash_contact(id=5050, name="Заброшенная", source="📞 Обзвон")
    await add_event(
        contact_id=5050,
        event_type=EventType.ADDED_TO_PIPELINE,
        created_at=datetime(2026, 5, 2, tzinfo=UTC),
    )
    await add_event(
        contact_id=5050,
        event_type=EventType.CONTACT_ARCHIVED,
        created_at=datetime(2026, 5, 20, tzinfo=UTC),
        created_by=666,
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    row = next((r for r in rows if r.id == 5050), None)
    assert row is not None
    assert row.status == "archived"
    assert row.manager_name == "Архиватор"
    assert row.program_type is None  # lost in trash
    assert row.pipeline_added_at == datetime(2026, 5, 2, tzinfo=UTC)  # from ADDED


async def test_archived_in_trash_outside_window_excluded(
    pg_pool: asyncpg.Pool,
    make_trash_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    # An archive that happened before the window must NOT resurface.
    from apps.potential.models.enums import EventType
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_trash_contact(id=5051, name="Старая")
    await add_event(
        contact_id=5051,
        event_type=EventType.CONTACT_ARCHIVED,
        created_at=datetime(2026, 3, 10, tzinfo=UTC),  # before window
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5051 not in {r.id for r in rows}


async def test_exited_outside_window_excluded(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    from apps.potential.models.enums import EventType
    from apps.potential.repositories.report_repo import ReportContactsRepository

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


async def test_returned_girl_attributed_to_who_returned_her(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    # Returned to calling: she stays in contacts but loses her manager
    # (assigned_to NULL). She must still show, grouped under the manager whose
    # return event is in the window.
    from apps.potential.models.enums import EventType
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=555, pseudonym="Возвратор")
    await make_contact(
        id=5040,
        assigned_to=None,  # lost her manager on return
        status="hot",
        pipeline_added_at=datetime(2026, 5, 2, tzinfo=UTC),
        name="Возвращённая",
    )
    await add_event(
        contact_id=5040,
        event_type=EventType.CONTACT_RETURNED_TO_QUEUE,
        created_at=datetime(2026, 5, 12, tzinfo=UTC),
        created_by=555,
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    row = next((r for r in rows if r.id == 5040), None)
    assert row is not None
    assert row.manager_name == "Возвратор"


async def test_exit_event_on_last_window_day_is_included(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    # Boundary: created_at < (end::date + 1) — an exit late on the LAST day is in.
    from apps.potential.models.enums import EventType
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=444, pseudonym="Ойша")
    await make_contact(
        id=5004,
        assigned_to=444,
        status="archived",
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=UTC),
        name="Зарина",
    )
    await add_event(
        contact_id=5004,
        event_type=EventType.CONTACT_ARCHIVED,
        created_at=datetime(2026, 5, 31, 23, 30, tzinfo=UTC),  # last day, 23:30
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5004 in {r.id for r in rows}


async def test_exit_event_next_day_excluded(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
    add_event: Callable[..., Awaitable[None]],
) -> None:
    from apps.potential.models.enums import EventType
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=445, pseudonym="Шахло")
    await make_contact(
        id=5005,
        assigned_to=445,
        status="archived",
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=UTC),
        name="Гулнора",
    )
    await add_event(
        contact_id=5005,
        event_type=EventType.CONTACT_ARCHIVED,
        created_at=datetime(2026, 6, 1, 0, 30, tzinfo=UTC),  # day after window end
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5005 not in {r.id for r in rows}


async def test_warm_active_girl_included(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    # The second member of status IN ('hot','warm') — not just 'hot'.
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=446, pseudonym="Дилбар")
    await make_contact(
        id=5006,
        assigned_to=446,
        status="warm",
        pipeline_added_at=datetime(2026, 5, 2, tzinfo=UTC),
        name="Камола",
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5006 in {r.id for r in rows}


async def test_missing_manager_renders_dash(
    pg_pool: asyncpg.Pool,
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    # LEFT JOIN + COALESCE: a girl assigned to a telegram_id with no managers row
    # still shows, under «—» (no FK on contacts.assigned_to).
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_contact(
        id=5007,
        assigned_to=99999,  # no managers row
        status="hot",
        pipeline_added_at=datetime(2026, 5, 3, tzinfo=UTC),
        name="Дина",
    )
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    row = next(r for r in rows if r.id == 5007)
    assert row.manager_name == "—"


async def test_get_active_manager_names_lists_active_operators_only(
    pg_pool: asyncpg.Pool,
    make_manager: Callable[..., Awaitable[int]],
) -> None:
    from apps.potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=90001, pseudonym="Aynura", role="manager")
    await make_manager(telegram_id=90002, pseudonym="Kamola", role="trainee")
    await make_manager(
        telegram_id=90003, pseudonym="Old", role="manager", is_active=False
    )
    await make_manager(telegram_id=90004, pseudonym="Boss", role="owner")
    repo = ReportContactsRepository(pg_pool)
    names = await repo.get_active_manager_names()
    assert "Aynura" in names and "Kamola" in names
    assert "Old" not in names  # inactive
    assert "Boss" not in names  # owner is the asker, not a pipeline operator
