"""Integration tests for CandidateEventsRepository + schema."""

from __future__ import annotations

import asyncpg
import pytest

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("db"),
    pytest.mark.asyncio(loop_scope="session"),
]


class TestSchema:
    async def test_candidate_events_table_has_expected_columns(
        self, test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        cols = await test_pool.fetch(
            """
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema='call_bot' AND table_name='candidate_events'
            ORDER BY ordinal_position
            """
        )
        colmap = {c["column_name"]: (c["data_type"], c["is_nullable"]) for c in cols}
        assert colmap["id"] == ("bigint", "NO")
        assert colmap["contact_id"] == ("bigint", "NO")
        assert colmap["event_type"] == ("text", "NO")
        assert colmap["payload"] == ("jsonb", "NO")
        assert colmap["created_at"] == ("timestamp with time zone", "NO")
        assert colmap["created_by"] == ("bigint", "YES")

    async def test_contacts_pipeline_added_at_exists(
        self, test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        row = await test_pool.fetchrow(
            """
            SELECT data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema='call_bot'
              AND table_name='contacts'
              AND column_name='pipeline_added_at'
            """
        )
        assert row is not None
        assert row["data_type"] == "timestamp with time zone"
        assert row["is_nullable"] == "YES"

    async def test_candidate_events_indexes_exist(
        self, test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        rows = await test_pool.fetch(
            """
            SELECT indexname FROM pg_indexes
            WHERE schemaname = 'call_bot'
              AND tablename IN ('candidate_events', 'contacts')
            """
        )
        indexes = {r["indexname"] for r in rows}
        assert "idx_events_contact_created_desc" in indexes
        assert "idx_events_type" in indexes
        assert "idx_contacts_pipeline_active" in indexes
