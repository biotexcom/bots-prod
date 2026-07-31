"""Integration: AdIntakeRepository against real local Postgres."""

from __future__ import annotations

import asyncpg
import pytest

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

from db.migrate import run_migrations  # noqa: E402
from libs.ad_intake import AdIntakeRepository  # noqa: E402
from libs.core.phone import normalize_phone, parse_uz_phone  # noqa: E402


async def _mk_manager(
    pool: asyncpg.Pool, tg: int, *, receives: bool, active: bool = True
) -> None:
    await pool.execute(
        "INSERT INTO call_bot.managers"
        " (telegram_id, pseudonym, role, is_active, receives_ad_leads)"
        " VALUES ($1, $2, 'trainee', $3, $4)",
        tg,
        f"RR{tg}",
        active,
        receives,
    )


async def test_create_assigns_source_status_and_phone(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    raw = parse_uz_phone("998901112233")
    assert raw is not None
    phone = normalize_phone(raw)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await repo.create_ad_contact_on_conn(
            conn,
            name="Гулнора",
            age=27,
            source="telegram_ad",
            assigned_to=8001,
            has_uz_phone=True,
        )
        await repo.replace_primary_phone_on_conn(conn, cid, phone=phone)

    row = await test_pool.fetchrow(
        "SELECT status, source, assigned_to, disposition, ad_first_called_at,"
        " has_uz_phone FROM call_bot.contacts WHERE id = $1",
        cid,
    )
    assert row is not None
    assert row["status"] == "assigned"
    assert row["source"] == "telegram_ad"
    assert row["assigned_to"] == 8001
    assert row["disposition"] is None
    assert row["ad_first_called_at"] is None
    assert row["has_uz_phone"] is True
    phones = await test_pool.fetch(
        "SELECT phone, is_primary, has_telegram FROM call_bot.contact_phones"
        " WHERE contact_id=$1",
        cid,
    )
    assert len(phones) == 1
    assert phones[0]["phone"] == phone
    assert phones[0]["is_primary"] is True
    assert phones[0]["has_telegram"] is False


async def test_find_live_contact_by_phone_ignores_assigned_to_null(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    raw = parse_uz_phone("998905556677")
    assert raw is not None
    phone = normalize_phone(raw)
    cid = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('X', 'new') RETURNING id"
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
        " VALUES ($1, $2, true)",
        cid,
        phone,
    )
    async with test_pool.acquire() as conn:
        match = await repo.find_live_contact_by_phone_on_conn(conn, phone)
    assert match is not None
    assert match.contact_id == cid
    assert match.status == "new"
    assert match.assigned_pseudonym is None


async def test_find_live_contact_by_phone_matches_a_plus_prefixed_row(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # Mouth 3 of the duplicate hole: the predicate was a single exact-string
    # compare, so a row the FORM stored as «+998…» was invisible to intake,
    # which passes digits. Both spellings are one number by digit key.
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    cid = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('P', 'new') RETURNING id"
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
        " VALUES ($1, $2, true)",
        cid,
        "+998905556688",
    )
    async with test_pool.acquire() as conn:
        match = await repo.find_live_contact_by_phone_on_conn(conn, "998905556688")
    assert match is not None
    assert match.contact_id == cid


async def test_find_trashed_contact_by_phone_matches_a_plus_prefixed_row(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    cid = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('PT', 'new') RETURNING id"
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
        " VALUES ($1, $2, true)",
        cid,
        "+998905556699",
    )
    await test_pool.execute("SELECT call_bot.move_to_trash($1, 'manual', NULL)", cid)
    async with test_pool.acquire() as conn:
        found = await repo.find_trashed_contact_by_phone_on_conn(conn, "998905556699")
    assert found == cid


async def test_pool_and_last_assigned(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    await _mk_manager(test_pool, 8101, receives=True)
    await _mk_manager(test_pool, 8102, receives=False)
    await _mk_manager(test_pool, 8103, receives=True, active=False)
    # 8101 already got one ad lead → has a last_assigned_at.
    await test_pool.execute(
        "INSERT INTO call_bot.contacts (name, status, source, assigned_to, assigned_at)"
        " VALUES ('old', 'called', 'telegram_ad', 8101, now())"
    )
    async with test_pool.acquire() as conn:
        pool_a = await repo.get_ad_receiver_seats_on_conn(
            conn, pool_flag_column="receives_ad_leads", recency_source="telegram_ad"
        )
    a_ids = {s.telegram_id for s in pool_a}
    assert a_ids == {8101}  # only active + receives_ad_leads
    assert next(s for s in pool_a if s.telegram_id == 8101).last_assigned_at is not None


async def test_seats_recency_is_per_source(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    await _mk_manager(test_pool, 8401, receives=True)
    # 8401's only assignment is a WHATSAPP-source contact → must NOT count when
    # measuring recency over the telegram_ad source.
    await test_pool.execute(
        "INSERT INTO call_bot.contacts (name, status, source, assigned_to, assigned_at)"
        " VALUES ('w', 'called', 'whatsapp', 8401, now())"
    )
    async with test_pool.acquire() as conn:
        seats = await repo.get_ad_receiver_seats_on_conn(
            conn, pool_flag_column="receives_ad_leads", recency_source="telegram_ad"
        )
    seat = next(s for s in seats if s.telegram_id == 8401)
    assert seat.last_assigned_at is None  # whatsapp assignment ignored for telegram_ad


async def test_seats_rejects_unknown_pool_column(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn:
        with pytest.raises(ValueError, match="pool_flag_column"):
            await repo.get_ad_receiver_seats_on_conn(
                conn,
                pool_flag_column="is_active; DROP TABLE",
                recency_source="telegram_ad",
            )


async def test_refresh_resets_first_called_and_reassigns(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    cid = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts"
        " (name, status, source, assigned_to, disposition, noanswer_streak,"
        " ad_first_called_at)"
        " VALUES ('Y','called','telegram_ad',8201,'no_answer',2, now())"
        " RETURNING id"
    )
    async with test_pool.acquire() as conn, conn.transaction():
        await repo.refresh_ad_contact_on_conn(
            conn, cid, source="telegram_ad", assigned_to=8202
        )
    row = await test_pool.fetchrow(
        "SELECT status, assigned_to, disposition, noanswer_streak, ad_first_called_at"
        " FROM call_bot.contacts WHERE id=$1",
        cid,
    )
    assert row is not None
    assert row["status"] == "assigned"
    assert row["assigned_to"] == 8202
    assert row["disposition"] is None
    assert row["noanswer_streak"] == 0
    assert row["ad_first_called_at"] is None


async def test_set_source_only(test_pool: asyncpg.Pool, cleanup_pg: None) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    cid = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, assigned_to)"
        " VALUES ('Z','hot',8301) RETURNING id"
    )
    async with test_pool.acquire() as conn, conn.transaction():
        await repo.set_source_on_conn(conn, cid, source="telegram_ad")
    row = await test_pool.fetchrow(
        "SELECT status, source, assigned_to FROM call_bot.contacts WHERE id=$1", cid
    )
    assert row is not None
    assert row["status"] == "hot"  # untouched
    assert row["source"] == "telegram_ad"
    assert row["assigned_to"] == 8301  # untouched


async def test_find_trashed_contact_by_phone(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    raw = parse_uz_phone("998907778899")
    assert raw is not None
    phone = normalize_phone(raw)
    # Create then trash a contact so contacts_trash + contact_phones_trash hold it.
    cid = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('T','new') RETURNING id"
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
        " VALUES ($1, $2, true)",
        cid,
        phone,
    )
    await test_pool.execute("SELECT call_bot.move_to_trash($1, 'manual', NULL)", cid)
    async with test_pool.acquire() as conn:
        found = await repo.find_trashed_contact_by_phone_on_conn(conn, phone)
        missing = await repo.find_trashed_contact_by_phone_on_conn(conn, "998900000000")
    assert found == cid  # original contact id preserved
    assert missing is None


async def test_find_trashed_contact_by_phone_returns_newest(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # Two contacts share one phone and are BOTH trashed → the NEWEST trashing
    # wins (E7 parity with the live lookup). Locks `ORDER BY trashed_at DESC`
    # against a silent flip to ASC, which would resurface the older row.
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    raw = parse_uz_phone("998909998877")
    assert raw is not None
    phone = normalize_phone(raw)

    async def _make_and_trash(name: str) -> int:
        cid: int = await test_pool.fetchval(
            "INSERT INTO call_bot.contacts (name, status) VALUES ($1,'new')"
            " RETURNING id",
            name,
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
            " VALUES ($1, $2, true)",
            cid,
            phone,
        )
        await test_pool.execute(
            "SELECT call_bot.move_to_trash($1, 'manual', NULL)", cid
        )
        return cid

    older = await _make_and_trash("Older")
    newer = await _make_and_trash("Newer")
    # Both move_to_trash calls may stamp the same now(); force a deterministic
    # recency gap so DESC vs ASC pick different rows.
    await test_pool.execute(
        "UPDATE call_bot.contacts_trash SET trashed_at = now() - interval '1 day'"
        " WHERE id = $1",
        older,
    )
    await test_pool.execute(
        "UPDATE call_bot.contacts_trash SET trashed_at = now() WHERE id = $1",
        newer,
    )
    async with test_pool.acquire() as conn:
        found = await repo.find_trashed_contact_by_phone_on_conn(conn, phone)
    assert found == newer  # newest trashing wins, not the older row


async def test_create_persists_null_name_and_age(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    del cleanup_pg
    await run_migrations(test_pool)
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await repo.create_ad_contact_on_conn(
            conn,
            name=None,
            age=None,
            source="whatsapp",
            assigned_to=None,
            has_uz_phone=True,
        )
    row = await test_pool.fetchrow(
        "SELECT name, age, source FROM call_bot.contacts WHERE id=$1", cid
    )
    assert row is not None
    assert row["name"] is None
    assert row["age"] is None
    assert row["source"] == "whatsapp"
