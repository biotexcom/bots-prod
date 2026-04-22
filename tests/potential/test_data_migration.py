"""Integration tests for potential 001_init.sql data migration."""

from __future__ import annotations

from pathlib import Path

import asyncpg
import pytest

from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "db"
    / "migrations"
    / "potential"
    / "001_init.sql"
)


async def _set_disposition(
    pool: asyncpg.Pool,
    contact_id: int,
    disposition: str,
    assigned_to: int = 12345,
    status: str = "hot",
) -> None:
    await pool.execute(
        """
        UPDATE call_bot.contacts
        SET disposition = $1, assigned_to = $2, status = $3,
            disposition_at = now()
        WHERE id = $4
        """,
        disposition,
        assigned_to,
        status,
        contact_id,
    )


class TestDataMigration:
    async def test_backfill_creates_added_to_pipeline_for_existing_hot(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        await _set_disposition(test_pool, c.id, "wants_program")

        # Clear any event created by the migration so we can re-run idempotently.
        await test_pool.execute(
            "DELETE FROM call_bot.candidate_events WHERE contact_id = $1",
            c.id,
        )

        # Re-apply the migration SQL directly.
        sql = _MIGRATION_PATH.read_text(encoding="utf-8")
        await test_pool.execute(sql)

        rows = await test_pool.fetch(
            "SELECT event_type, payload, created_by FROM call_bot.candidate_events "
            "WHERE contact_id = $1",
            c.id,
        )
        assert len(rows) == 1
        assert rows[0]["event_type"] == "added_to_pipeline"
        assert rows[0]["payload"]["disposition"] == "wants_program"
        assert rows[0]["payload"]["migrated_from_sheets"] is True
        assert rows[0]["created_by"] == 12345

        contact_row = await test_pool.fetchrow(
            "SELECT pipeline_added_at FROM call_bot.contacts WHERE id = $1",
            c.id,
        )
        assert contact_row is not None
        assert contact_row["pipeline_added_at"] is not None

    async def test_backfill_is_idempotent(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        await _set_disposition(test_pool, c.id, "thinking")
        await test_pool.execute(
            "DELETE FROM call_bot.candidate_events WHERE contact_id = $1",
            c.id,
        )

        sql = _MIGRATION_PATH.read_text(encoding="utf-8")
        await test_pool.execute(sql)
        await test_pool.execute(sql)

        count = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1",
            c.id,
        )
        assert count == 1

    async def test_backfill_skips_archived(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        await _set_disposition(
            test_pool,
            c.id,
            "wants_program",
            status="archived",
        )
        await test_pool.execute(
            "DELETE FROM call_bot.candidate_events WHERE contact_id = $1",
            c.id,
        )

        sql = _MIGRATION_PATH.read_text(encoding="utf-8")
        await test_pool.execute(sql)

        count = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1",
            c.id,
        )
        assert count == 0

    async def test_backfill_skips_unassigned(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        # Set disposition but not assigned_to
        await test_pool.execute(
            """
            UPDATE call_bot.contacts
            SET disposition = 'manually_added', status = 'hot'
            WHERE id = $1
            """,
            c.id,
        )
        await test_pool.execute(
            "DELETE FROM call_bot.candidate_events WHERE contact_id = $1",
            c.id,
        )

        sql = _MIGRATION_PATH.read_text(encoding="utf-8")
        await test_pool.execute(sql)

        count = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1",
            c.id,
        )
        assert count == 0
