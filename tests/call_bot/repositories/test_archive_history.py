"""get_archive_history_by_contact returns newest reason + true total count."""

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_TRASH_ID_BASE = 900_000


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _live_contact_with_phone(pool: asyncpg.Pool, phone: str) -> int:
    cid: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status)"
        " VALUES ('Live','new') RETURNING id"
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones"
        " (contact_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        cid,
        phone,
    )
    return cid


async def _trash_record(
    pool: asyncpg.Pool, trash_id: int, phone: str, reason: str
) -> None:
    # contacts_trash.id has no auto-default (migration 005 preserves the
    # original contact id), so supply an explicit unique id here.
    await pool.execute(
        "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by)"
        " VALUES ($1, 'Old', $2, 1)",
        trash_id,
        reason,
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones_trash"
        " (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        trash_id,
        phone,
    )


async def test_returns_newest_reason_and_count(test_pool: asyncpg.Pool) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998901112233"
    cid = await _live_contact_with_phone(test_pool, phone)
    await _trash_record(test_pool, _TRASH_ID_BASE + 1, phone, "wrong_gender")
    await _trash_record(test_pool, _TRASH_ID_BASE + 2, phone, "rejected")  # newest

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.count == 2
    assert history.reason == "rejected"


async def test_shared_multi_phone_archive_counts_once(
    test_pool: asyncpg.Pool,
) -> None:
    # One past archive record that shared TWO phones with the now-live contact
    # must count as a SINGLE archive — not once per shared phone.
    repo = ContactPhoneRepository(test_pool)
    p1, p2 = "998904440001", "998904440002"
    cid: int = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status)"
        " VALUES ('Live','new') RETURNING id"
    )
    for ph in (p1, p2):
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones"
            " (contact_id, phone, country_code, is_primary)"
            " VALUES ($1, $2, 'UZ', false)",
            cid,
            ph,
        )
    trash_id = _TRASH_ID_BASE + 20
    await test_pool.execute(
        "INSERT INTO call_bot.contacts_trash"
        " (id, name, trash_reason, trashed_by, trashed_at)"
        " VALUES ($1, 'Old', 'rejected', 1, '2026-05-10 10:00+00')",
        trash_id,
    )
    for ph in (p1, p2):
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones_trash"
            " (contact_trash_id, phone, country_code, is_primary)"
            " VALUES ($1, $2, 'UZ', false)",
            trash_id,
            ph,
        )

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.count == 1  # one archive record, not two (one per shared phone)
    assert history.reason == "rejected"


async def test_returns_none_when_no_trash(test_pool: asyncpg.Pool) -> None:
    repo = ContactPhoneRepository(test_pool)
    cid = await _live_contact_with_phone(test_pool, "998900000000")
    assert await repo.get_archive_history_by_contact(cid) is None


async def _archive_event(
    pool: asyncpg.Pool,
    contact_id: int,
    *,
    reason_code: str,
    full_ru: str = "",
    full_uz: str = "",
) -> None:
    # contact_id of a contact_archived event == the OLD contact id == the
    # preserved contacts_trash.id (migration 005). payload is jsonb; ->> reads
    # the text values back in the repo query.
    await pool.execute(
        "INSERT INTO call_bot.candidate_events"
        " (contact_id, event_type, payload, created_by)"
        " VALUES ($1, 'contact_archived', $2::jsonb, 1)",
        contact_id,
        {
            "reason_code": reason_code,
            "full_ru": full_ru,
            "full_uz": full_uz,
        },
    )


async def test_potential_archive_returns_event_free_text(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998905550001"
    cid = await _live_contact_with_phone(test_pool, phone)
    trash_id = _TRASH_ID_BASE + 10
    # Potential archive writes generic trash_reason but a rich event.
    await _trash_record(test_pool, trash_id, phone, "archived_by_manager")
    await _archive_event(
        test_pool, trash_id, reason_code="manager_custom", full_ru="камни в почках"
    )

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.reason_code == "manager_custom"
    assert history.full_ru == "камни в почках"
    assert history.reason == "archived_by_manager"  # trash_reason untouched


async def test_event_payload_missing_text_keys_coalesces_to_empty(
    test_pool: asyncpg.Pool,
) -> None:
    # A legacy/partial event payload that OMITS full_ru/full_uz keys → SQL
    # `payload->>'full_ru'` is NULL → repo coalesces to "" (database.md §20
    # JSONB-evolution: readers tolerate missing keys).
    repo = ContactPhoneRepository(test_pool)
    phone = "998905550009"
    cid = await _live_contact_with_phone(test_pool, phone)
    trash_id = _TRASH_ID_BASE + 30
    await _trash_record(test_pool, trash_id, phone, "archived_by_manager")
    await test_pool.execute(
        "INSERT INTO call_bot.candidate_events"
        " (contact_id, event_type, payload, created_by)"
        " VALUES ($1, 'contact_archived', $2::jsonb, 1)",
        trash_id,
        {"reason_code": "manager_custom"},  # no full_ru / full_uz keys at all
    )

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.reason_code == "manager_custom"
    assert history.full_ru == ""  # NULL JSONB key → "" (not None, not a crash)
    assert history.full_uz == ""


async def test_obzvon_archive_has_no_event(test_pool: asyncpg.Pool) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998905550002"
    cid = await _live_contact_with_phone(test_pool, phone)
    await _trash_record(test_pool, _TRASH_ID_BASE + 11, phone, "rejected")

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.reason_code is None  # no candidate_events row → obzvon path
    assert history.reason == "rejected"
    assert history.full_ru == ""


async def test_newest_row_event_wins_over_older_obzvon(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998905550003"
    cid = await _live_contact_with_phone(test_pool, phone)
    # Older trash row from обзвон (no event).
    older = _TRASH_ID_BASE + 12
    await test_pool.execute(
        "INSERT INTO call_bot.contacts_trash"
        " (id, name, trash_reason, trashed_by, trashed_at)"
        " VALUES ($1, 'Old', 'rejected', 1, '2026-05-01 10:00+00')",
        older,
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones_trash"
        " (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        older,
        phone,
    )
    # Newer trash row from Потенциальные (has event).
    newer = _TRASH_ID_BASE + 13
    await test_pool.execute(
        "INSERT INTO call_bot.contacts_trash"
        " (id, name, trash_reason, trashed_by, trashed_at)"
        " VALUES ($1, 'New', 'archived_by_manager', 1, '2026-05-20 10:00+00')",
        newer,
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones_trash"
        " (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        newer,
        phone,
    )
    await _archive_event(
        test_pool, newer, reason_code="doctor_reject_reused", full_ru="отказ врача"
    )

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.count == 2  # both trash rows counted
    assert history.reason_code == "doctor_reject_reused"  # newest row's event
    assert history.full_ru == "отказ врача"
