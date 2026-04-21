"""Migration runner integration tests."""

from __future__ import annotations

import asyncpg
import pytest

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("db"),
    pytest.mark.asyncio(loop_scope="session"),
]


class TestRunMigrations:
    async def test_creates_applied_migrations_table(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        """First run creates the tracking table."""
        await run_migrations(test_pool)

        exists = await test_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'call_bot' AND table_name = 'applied_migrations')"
        )
        assert exists is True

    async def test_applies_init_migration(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        """001_init.sql is recorded as applied."""
        await run_migrations(test_pool)

        row = await test_pool.fetchrow(
            "SELECT filename FROM call_bot.applied_migrations "
            "WHERE filename = '001_init.sql'"
        )
        assert row is not None

    async def test_skips_already_applied(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Running twice doesn't re-apply migrations."""
        await run_migrations(test_pool)
        count_before = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.applied_migrations"
        )

        await run_migrations(test_pool)
        count_after = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.applied_migrations"
        )

        assert count_after == count_before

    async def test_applies_in_filename_order_per_namespace(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Per-namespace filenames are applied in sorted order.

        After Phase S1b migration 003, the runner iterates multiple namespaces;
        sort order is per-namespace, not global.
        """
        await run_migrations(test_pool)

        rows = await test_pool.fetch(
            "SELECT namespace, filename FROM call_bot.applied_migrations "
            "ORDER BY namespace, applied_at"
        )
        by_ns: dict[str, list[str]] = {}
        for r in rows:
            by_ns.setdefault(r["namespace"], []).append(r["filename"])
        for ns, files in by_ns.items():
            assert files == sorted(files), f"namespace {ns} out of order: {files}"

    async def test_schema_tables_exist_after_migration(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        """After 001_init.sql, all call_bot tables exist."""
        await run_migrations(test_pool)

        for table in (
            "contacts",
            "contacts_trash",
            "contact_phones",
            "contact_phones_trash",
            "managers",
        ):
            exists = await test_pool.fetchval(
                "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = 'call_bot' AND table_name = $1)",
                table,
            )
            assert exists is True, f"Table call_bot.{table} missing"

    async def test_applied_migrations_has_namespace_column(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Migration 003 adds namespace column with composite PK."""
        await run_migrations(test_pool)

        has_namespace = await test_pool.fetchval(
            """
            SELECT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'call_bot'
                  AND table_name = 'applied_migrations'
                  AND column_name = 'namespace'
                  AND is_nullable = 'NO'
            )
            """
        )
        assert has_namespace is True

        row = await test_pool.fetchrow(
            "SELECT namespace FROM call_bot.applied_migrations "
            "WHERE filename = '001_init.sql'"
        )
        assert row is not None
        assert row["namespace"] == "call_bot"
