"""Verify migration 014: digit-keyed phone de-dup + UNIQUE + one-time cleanup."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.protocols import PhoneRow
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

_MIGRATION_014 = (
    Path(__file__).resolve().parents[4]
    / "db/migrations/call_bot/014_contact_phones_unique.sql"
)


def _section_a_cleanup_sql() -> str:
    """The §(a) one-time cleanup, read VERBATIM from the shipped migration with
    only the table name swapped to the unconstrained temp table. Executing the
    real file (not a hand-copy) means this test can never drift from §(a)."""
    text = _MIGRATION_014.read_text(encoding="utf-8")
    block = text[text.index("-- (a)") : text.index("-- (b)")]
    return block.replace("call_bot.contact_phones", "cp_clean")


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
                    {"phone": "998975092200", "is_primary": True},
                    {
                        "phone": "998975092200",
                        "is_primary": False,
                        "has_telegram": True,
                        "telegram_username": "zaynab",
                    },
                ],
            ),
        )
        assert len(result) == 1
        merged = result[0]
        assert merged.phone == "998975092200"  # lab-one §4.22: stored as digits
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
                    {"phone": "998900000001", "is_primary": True},
                    {"phone": "998900000002", "is_primary": False},
                    {"phone": "998900000001", "has_whatsapp": True},
                ],
            ),
        )
        assert [p.phone for p in result] == ["998900000001", "998900000002"]
        assert result[0].has_whatsapp is True  # A-dup's flag merged in

    async def test_mixed_format_same_digits_merge(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # Form writes "+998…", ad-intake writes "998…": same digits -> one row.
        # Distinct country_code on each input locks first-seen (min ord) survival.
        result = await phone_repo.replace_phones(
            contact.id,
            cast(
                "list[PhoneRow]",
                [
                    {
                        "phone": "998975092200",
                        "is_primary": True,
                        "country_code": "UZ",
                    },
                    {
                        "phone": "998975092200",
                        "has_telegram": True,
                        "country_code": "KZ",
                    },
                ],
            ),
        )
        assert len(result) == 1
        assert result[0].has_telegram is True
        assert result[0].country_code == "UZ"  # first-seen country wins the merge

    async def test_two_distinct_primaries_both_survive(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # Dedup keys on DIGITS, not the primary flag: two DIFFERENT numbers each
        # flagged primary are distinct rows and both pass through untouched
        # (single-primary is the form's invariant, not the RPC's).
        result = await phone_repo.replace_phones(
            contact.id,
            cast(
                "list[PhoneRow]",
                [
                    {"phone": "998900000001", "is_primary": True},
                    {"phone": "998900000002", "is_primary": True},
                ],
            ),
        )
        assert len(result) == 2
        assert all(p.is_primary for p in result)

    async def test_empty_array_clears_all_phones(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await phone_repo.replace_phones(
            contact.id,
            cast("list[PhoneRow]", [{"phone": "998900000003", "is_primary": True}]),
        )
        # Replace-with-empty wipes every phone and returns nothing — no all-NULL
        # row leaks out of the merge CTE, no error.
        result = await phone_repo.replace_phones(contact.id, [])
        assert result == []
        remaining = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contact_phones WHERE contact_id = $1",
            contact.id,
        )
        assert remaining == 0


class TestUniqueConstraint:
    async def test_direct_duplicate_insert_raises(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        # lab-one §4.22: the raw text is digits everywhere now (the CHECK sees
        # to that), so this proves what survives — the digit-keyed index still
        # rejects the SAME number twice for one contact.
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            contact.id,
            "998975092200",
        )
        with pytest.raises(asyncpg.UniqueViolationError):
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
            "998975092200",
        )
        # Index is per-contact: the same number may belong to a different card.
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            c2.id,
            "998975092200",
        )


class TestCleanupLogic:
    """The one-time cleanup runs against the live (now-constrained) table, so it
    cannot be re-seeded there. Verify the migration's ACTUAL §(a) SQL — read
    verbatim from the file — on an unconstrained TEMP table, so the test can
    never drift from the shipped statement (see `_section_a_cleanup_sql`)."""

    async def test_cleanup_collapses_groups_and_merges_flags(
        self, test_pool: asyncpg.Pool
    ) -> None:
        async with test_pool.acquire() as conn, conn.transaction():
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
                "(1, '998975092200', true,  false, NULL,     false),"
                "(1, '998975092200', false, true,  'zaynab', false),"
                "(1, '998975092200',  false, false, NULL,     true)"
            )
            # contact 2: a single distinct number — must survive untouched.
            await conn.execute(
                "INSERT INTO cp_clean (contact_id, phone, is_primary)"
                " VALUES (2, '998900000009', true)"
            )
            # The lowest id of contact 1's dup group is the survivor §(a) keeps.
            expected_keep_id = await conn.fetchval(
                "SELECT min(id) FROM cp_clean WHERE contact_id = 1"
            )
            # Execute the migration's REAL §(a) (table name swapped to cp_clean).
            await conn.execute(_section_a_cleanup_sql())
            rows = await conn.fetch(
                "SELECT id, contact_id, phone, is_primary, has_telegram,"
                " telegram_username, has_whatsapp FROM cp_clean"
                " ORDER BY contact_id, id"
            )
        by_contact = {r["contact_id"]: r for r in rows}
        assert len(rows) == 2  # one row per contact after merge
        merged = by_contact[1]
        assert merged["id"] == expected_keep_id  # survivor is the lowest-id row
        assert merged["is_primary"] is True
        assert merged["has_telegram"] is True
        assert merged["has_whatsapp"] is True
        assert merged["telegram_username"] == "zaynab"
        assert by_contact[2]["phone"] == "998900000009"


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
