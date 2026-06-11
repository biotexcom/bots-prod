"""Verify Phase B migration 013: has_uz_phone column, backfill, assign gating."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _mk(pool: asyncpg.Pool, *, status: str = "new") -> int:
    cid: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('t', $1) RETURNING id",
        status,
    )
    return cid


async def _phone(pool: asyncpg.Pool, cid: int, phone: str) -> None:
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
        " VALUES ($1, $2, true)",
        cid,
        phone,
    )


class TestMigration013:
    async def test_column_exists_not_null_default_false(
        self, test_pool: asyncpg.Pool
    ) -> None:
        col = await test_pool.fetchrow(
            """SELECT is_nullable, column_default FROM information_schema.columns
               WHERE table_schema='call_bot' AND table_name='contacts'
                 AND column_name='has_uz_phone'"""
        )
        assert col is not None
        assert col["is_nullable"] == "NO"
        assert "false" in (col["column_default"] or "")

    async def test_backfill_tolerates_both_storage_formats(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        with_plus = await _mk(test_pool)
        await _phone(test_pool, with_plus, "+998901234567")
        no_plus = await _mk(test_pool)
        await _phone(test_pool, no_plus, "998901234568")
        foreign = await _mk(test_pool)
        await _phone(test_pool, foreign, "79161234567")
        # Re-run the backfill UPDATE shape on these rows.
        await test_pool.execute(
            """UPDATE call_bot.contacts c SET has_uz_phone = EXISTS (
                   SELECT 1 FROM call_bot.contact_phones cp
                   WHERE cp.contact_id = c.id AND cp.phone ~ '^\\+?998[0-9]{9}$')
               WHERE c.id = ANY($1::bigint[])""",
            [with_plus, no_plus, foreign],
        )
        rows = await test_pool.fetch(
            "SELECT id, has_uz_phone FROM call_bot.contacts"
            " WHERE id = ANY($1::bigint[])",
            [with_plus, no_plus, foreign],
        )
        got = {r["id"]: r["has_uz_phone"] for r in rows}
        assert got[with_plus] is True
        assert got[no_plus] is True
        assert got[foreign] is False

    async def test_assign_batch_excludes_no_uz(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        cid = await _mk(test_pool)  # new, has_uz_phone defaults false
        await _phone(test_pool, cid, "79161234567")
        rows = await test_pool.fetch(
            "SELECT * FROM call_bot.assign_batch($1, 50, 0)", 555_001
        )
        assert all(r["id"] != cid for r in rows)

    async def test_assign_batch_includes_uz(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        cid = await _mk(test_pool)
        await _phone(test_pool, cid, "+998901234567")
        await test_pool.execute(
            "UPDATE call_bot.contacts SET has_uz_phone = true WHERE id = $1", cid
        )
        rows = await test_pool.fetch(
            "SELECT * FROM call_bot.assign_batch($1, 50, 0)", 555_002
        )
        assert any(r["id"] == cid for r in rows)

    async def test_assign_priority_batch_excludes_no_uz(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        # The migration gates BOTH assign functions; the ad-lead priority path
        # must also drop a foreign-only lead (has_uz_phone defaults false).
        cid = await test_pool.fetchval(
            "INSERT INTO call_bot.contacts (name, status, source)"
            " VALUES ('t', 'new', 'telegram_ad') RETURNING id"
        )
        await _phone(test_pool, cid, "79161234567")
        rows = await test_pool.fetch(
            "SELECT * FROM call_bot.assign_priority_batch($1, 50, $2)",
            555_003,
            ["telegram_ad"],
        )
        assert all(r["id"] != cid for r in rows)

    async def test_assign_priority_batch_includes_uz(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        cid = await test_pool.fetchval(
            "INSERT INTO call_bot.contacts (name, status, source, has_uz_phone)"
            " VALUES ('t', 'new', 'telegram_ad', true) RETURNING id"
        )
        await _phone(test_pool, cid, "+998901234567")
        rows = await test_pool.fetch(
            "SELECT * FROM call_bot.assign_priority_batch($1, 50, $2)",
            555_004,
            ["telegram_ad"],
        )
        assert any(r["id"] == cid for r in rows)
