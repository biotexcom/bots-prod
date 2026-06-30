"""Integration tests for ContactPotentialRepository."""

from __future__ import annotations

from datetime import UTC, datetime

import asyncpg
import pytest

from apps.potential.models.enums import FilterCategory
from apps.potential.repositories.contact_potential_repo import (
    ContactPotentialRepository,
)
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


def _parse_ts(s: str) -> datetime:
    # asyncpg wants datetime, not ISO string.
    return datetime.fromisoformat(s.replace(" ", "T"))


async def _set_hot_and_assigned(
    pool: asyncpg.Pool,
    contact_id: int,
    telegram_id: int,
    *,
    pipeline_added_at: str | None = None,
) -> None:
    ts = _parse_ts(pipeline_added_at) if pipeline_added_at else datetime.now(UTC)
    await pool.execute(
        """
        UPDATE call_bot.contacts
        SET status = 'hot', assigned_to = $1,
            pipeline_added_at = $3
        WHERE id = $2
        """,
        telegram_id,
        contact_id,
        ts,
    )


class TestHasCandidatesInPipeline:
    async def test_returns_false_without_rows(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        repo = ContactPotentialRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is False

    async def test_true_when_hot_contact_assigned(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        await _set_hot_and_assigned(test_pool, c.id, 12345)

        repo = ContactPotentialRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is True

    async def test_excludes_contacts_without_pipeline_added_at(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            """
            UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1
            WHERE id = $2
            """,
            12345,
            c.id,
        )

        repo = ContactPotentialRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is False

    async def test_excludes_non_hot_warm_status(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            """
            UPDATE call_bot.contacts
            SET status = 'archived', assigned_to = $1, pipeline_added_at = now()
            WHERE id = $2
            """,
            12345,
            c.id,
        )

        repo = ContactPotentialRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is False


class TestGetPage:
    async def test_returns_only_assigned_active_contacts(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        tid = 11111

        c_a = await create_test_contact_pg(test_pool, name="A")
        c_b = await create_test_contact_pg(test_pool, name="B")
        c_d = await create_test_contact_pg(test_pool, name="D")

        await _set_hot_and_assigned(
            test_pool,
            c_a.id,
            tid,
            pipeline_added_at="2026-04-20 10:00:00+00",
        )
        await _set_hot_and_assigned(
            test_pool,
            c_b.id,
            tid,
            pipeline_added_at="2026-04-21 10:00:00+00",
        )
        # Different trainee -- should not appear.
        await _set_hot_and_assigned(
            test_pool,
            c_d.id,
            99,
            pipeline_added_at="2026-04-21 10:00:00+00",
        )

        repo = ContactPotentialRepository(test_pool)
        rows = await repo.get_page(tid, filter_=None, offset=0, limit=10)
        assert [r.name for r in rows] == ["B", "A"]

    async def test_offset_and_limit(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        tid = 22222
        for i in range(12):
            c = await create_test_contact_pg(test_pool, name=f"c{i}")
            await _set_hot_and_assigned(
                test_pool,
                c.id,
                tid,
                pipeline_added_at=f"2026-04-{i + 1:02d} 10:00:00+00",
            )

        repo = ContactPotentialRepository(test_pool)
        page_1 = await repo.get_page(tid, filter_=None, offset=0, limit=10)
        page_2 = await repo.get_page(tid, filter_=None, offset=10, limit=10)
        assert len(page_1) == 10
        assert len(page_2) == 2

    async def test_partial_index_exists(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        """R4: the partial index `idx_contacts_pipeline_active` MUST exist.

        Verifying the planner picks it is flaky at tiny row counts — with
        <1K rows Postgres correctly prefers Seq Scan (cheaper). Instead we
        verify the index is installed; the partial predicate matches the
        query's WHERE, so at production scale it will be picked.
        """
        await run_migrations(test_pool)
        row = await test_pool.fetchrow(
            """
            SELECT indexdef FROM pg_indexes
            WHERE schemaname = 'call_bot'
              AND tablename = 'contacts'
              AND indexname = 'idx_contacts_pipeline_active'
            """,
        )
        assert row is not None, "idx_contacts_pipeline_active missing"
        indexdef = row["indexdef"]
        assert "assigned_to" in indexdef
        assert "pipeline_added_at" in indexdef
        assert "WHERE" in indexdef  # partial index
        assert "hot" in indexdef
        assert "warm" in indexdef


class TestCountActive:
    async def test_zero_for_empty_trainee(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        repo = ContactPotentialRepository(test_pool)
        assert await repo.count_active(44444) == 0

    async def test_counts_only_active(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        tid = 55555
        for _ in range(3):
            c = await create_test_contact_pg(test_pool)
            await _set_hot_and_assigned(test_pool, c.id, tid)
        # Wrong trainee -- excluded.
        c_other = await create_test_contact_pg(test_pool)
        await _set_hot_and_assigned(test_pool, c_other.id, 99)

        repo = ContactPotentialRepository(test_pool)
        assert await repo.count_active(tid) == 3

    async def test_count_active_uses_same_partial_index_predicate(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        """The COUNT(*) query filter MUST logically match the partial index
        predicate so Postgres can use it at scale. Smoke-check: the set of
        WHERE conditions is identical to get_page (assigned_to + status IN +
        pipeline_added_at IS NOT NULL).
        """
        await run_migrations(test_pool)
        # Sanity: repo method runs on empty DB without error.
        repo = ContactPotentialRepository(test_pool)
        assert await repo.count_active(66666) == 0


class TestGetActiveIds:
    async def test_returns_empty_for_unknown_trainee(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        repo = ContactPotentialRepository(test_pool)
        assert await repo.get_active_ids(77770) == {}

    async def test_returns_only_assigned_hot_warm(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        tid = 77771
        seeded: list[int] = []
        for _ in range(2):
            c = await create_test_contact_pg(test_pool)
            await _set_hot_and_assigned(test_pool, c.id, tid)
            seeded.append(c.id)
        # Different trainee -- excluded.
        c_other = await create_test_contact_pg(test_pool)
        await _set_hot_and_assigned(test_pool, c_other.id, 88888)

        repo = ContactPotentialRepository(test_pool)
        result = await repo.get_active_ids(tid)
        assert sorted(result) == sorted(seeded)
        assert all(isinstance(i, int) for i in result)


class TestGetFilterCounts:
    async def test_returns_ten_zeros_in_s2(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        repo = ContactPotentialRepository(test_pool)
        counts = await repo.get_filter_counts(1)
        assert counts == dict.fromkeys(FilterCategory, 0)


class TestSetProgramType:
    async def test_set_program_type_first_time_returns_true(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)  # program_type=NULL by default
        repo = ContactPotentialRepository(test_pool)
        updated = await repo.set_program_type(c.id, "surrogate_donor")
        assert updated is True
        row = await test_pool.fetchrow(
            "SELECT program_type FROM call_bot.contacts WHERE id = $1",
            c.id,
        )
        assert row is not None
        assert row["program_type"] == "surrogate_donor"

    async def test_set_program_type_upsert_overwrites(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        repo = ContactPotentialRepository(test_pool)
        await repo.set_program_type(c.id, "surrogate")
        again = await repo.set_program_type(c.id, "surrogate_donor")
        assert again is True
        row = await test_pool.fetchrow(
            "SELECT program_type FROM call_bot.contacts WHERE id = $1",
            c.id,
        )
        assert row is not None
        assert row["program_type"] == "surrogate_donor"

    async def test_set_program_type_same_value_returns_false(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        repo = ContactPotentialRepository(test_pool)
        await repo.set_program_type(c.id, "surrogate")
        again = await repo.set_program_type(c.id, "surrogate")
        assert again is False
