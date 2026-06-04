"""Verify migration 014: digit-keyed phone de-dup + UNIQUE + one-time cleanup."""

from __future__ import annotations

from typing import cast

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.protocols import PhoneRow
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


@pytest_asyncio.fixture
async def phone_repo(test_pool: asyncpg.Pool) -> ContactPhoneRepository:
    return ContactPhoneRepository(test_pool)


class TestRpcDedup:
    async def test_same_number_twice_merges_to_one_row(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # Same number entered twice: row 1 is the ⭐ primary with no messengers,
        # row 2 ticks Telegram with a username. Expect ONE merged row.
        result = await phone_repo.replace_phones(
            contact.id,
            cast(
                "list[PhoneRow]",
                [
                    {"phone": "+998975092200", "is_primary": True},
                    {
                        "phone": "+998975092200",
                        "is_primary": False,
                        "has_telegram": True,
                        "telegram_username": "zaynab",
                    },
                ],
            ),
        )
        assert len(result) == 1
        merged = result[0]
        assert merged.phone == "+998975092200"  # first-seen text kept
        assert merged.is_primary is True  # bool_or
        assert merged.has_telegram is True  # bool_or
        assert merged.telegram_username == "zaynab"  # first non-null username

    async def test_preserves_input_order_of_distinct_numbers(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # [A, B, A-dup] -> merged A keeps min ordinal (1) so it stays before B.
        result = await phone_repo.replace_phones(
            contact.id,
            cast(
                "list[PhoneRow]",
                [
                    {"phone": "+998900000001", "is_primary": True},
                    {"phone": "+998900000002", "is_primary": False},
                    {"phone": "+998900000001", "has_whatsapp": True},
                ],
            ),
        )
        assert [p.phone for p in result] == ["+998900000001", "+998900000002"]
        assert result[0].has_whatsapp is True  # A-dup's flag merged in

    async def test_mixed_format_same_digits_merge(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # Form writes "+998…", ad-intake writes "998…": same digits -> one row.
        result = await phone_repo.replace_phones(
            contact.id,
            cast(
                "list[PhoneRow]",
                [
                    {"phone": "+998975092200", "is_primary": True},
                    {"phone": "998975092200", "has_telegram": True},
                ],
            ),
        )
        assert len(result) == 1
        assert result[0].has_telegram is True


class TestUniqueConstraint:
    async def test_direct_duplicate_insert_raises(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            contact.id,
            "+998975092200",
        )
        with pytest.raises(asyncpg.UniqueViolationError):
            # Same digits, different raw text -> digit-keyed index still rejects.
            await test_pool.execute(
                "INSERT INTO call_bot.contact_phones (contact_id, phone)"
                " VALUES ($1, $2)",
                contact.id,
                "998975092200",
            )

    async def test_same_digits_allowed_on_different_contacts(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        c1 = await create_test_contact_pg(test_pool)
        c2 = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            c1.id,
            "+998975092200",
        )
        # Index is per-contact: the same number may belong to a different card.
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            c2.id,
            "+998975092200",
        )


class TestCleanupLogic:
    """The one-time cleanup runs against the live (now-constrained) table, so it
    cannot be re-seeded there. Verify its EXACT SQL shape on a TEMP table that
    has no constraint. Kept in sync with migration 014 §(a)."""

    async def test_cleanup_collapses_groups_and_merges_flags(
        self, test_pool: asyncpg.Pool
    ) -> None:
        async with test_pool.acquire() as conn:
            async with conn.transaction():
                # INCLUDING IDENTITY gives the temp table its OWN id sequence
                # (so id auto-generates and min(id) works); INCLUDING does NOT
                # copy the unique index, so we can still seed duplicate rows.
                await conn.execute(
                    "CREATE TEMP TABLE cp_clean "
                    "(LIKE call_bot.contact_phones "
                    " INCLUDING DEFAULTS INCLUDING IDENTITY) "
                    "ON COMMIT DROP"
                )
                # contact 1: three rows, same number, flags spread across rows.
                await conn.execute(
                    "INSERT INTO cp_clean "
                    "(contact_id, phone, is_primary, has_telegram, "
                    " telegram_username, has_whatsapp) VALUES "
                    "(1, '+998975092200', true,  false, NULL,     false),"
                    "(1, '+998975092200', false, true,  'zaynab', false),"
                    "(1, '998975092200',  false, false, NULL,     true)"
                )
                # contact 2: a single distinct number — must survive untouched.
                await conn.execute(
                    "INSERT INTO cp_clean (contact_id, phone, is_primary)"
                    " VALUES (2, '+998900000009', true)"
                )
                # --- migration 014 §(a), table name swapped to cp_clean ---
                await conn.execute(
                    """
                    WITH grouped AS (
                        SELECT contact_id,
                               regexp_replace(phone, '\\D', '', 'g') AS digits,
                               min(id) AS keep_id,
                               bool_or(is_primary) AS is_primary,
                               bool_or(has_telegram) AS has_telegram,
                               bool_or(has_whatsapp) AS has_whatsapp,
                               (array_agg(telegram_username)
                                  FILTER (WHERE telegram_username IS NOT NULL))[1]
                                  AS username
                        FROM cp_clean
                        GROUP BY contact_id, regexp_replace(phone, '\\D', '', 'g')
                        HAVING count(*) > 1
                    )
                    UPDATE cp_clean cp
                    SET is_primary = g.is_primary,
                        has_telegram = g.has_telegram,
                        has_whatsapp = g.has_whatsapp,
                        telegram_username = COALESCE(cp.telegram_username, g.username)
                    FROM grouped g WHERE cp.id = g.keep_id
                    """
                )
                await conn.execute(
                    """
                    DELETE FROM cp_clean cp USING (
                        SELECT id, min(id) OVER (
                            PARTITION BY contact_id,
                                regexp_replace(phone, '\\D', '', 'g')) AS keep_id
                        FROM cp_clean
                    ) x WHERE cp.id = x.id AND x.id <> x.keep_id
                    """
                )
                rows = await conn.fetch(
                    "SELECT contact_id, phone, is_primary, has_telegram,"
                    " telegram_username, has_whatsapp FROM cp_clean"
                    " ORDER BY contact_id, id"
                )
        by_contact = {r["contact_id"]: r for r in rows}
        assert len(rows) == 2  # one row per contact after merge
        merged = by_contact[1]
        assert merged["is_primary"] is True
        assert merged["has_telegram"] is True
        assert merged["has_whatsapp"] is True
        assert merged["telegram_username"] == "zaynab"
        assert by_contact[2]["phone"] == "+998900000009"


class TestPostMigrationInvariant:
    async def test_no_duplicate_digit_groups_remain(
        self, test_pool: asyncpg.Pool
    ) -> None:
        dup = await test_pool.fetch(
            "SELECT contact_id, regexp_replace(phone, '\\D', '', 'g') AS d,"
            " count(*) FROM call_bot.contact_phones"
            " GROUP BY contact_id, regexp_replace(phone, '\\D', '', 'g')"
            " HAVING count(*) > 1"
        )
        assert dup == []
