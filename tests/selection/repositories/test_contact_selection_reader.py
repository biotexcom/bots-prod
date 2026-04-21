"""Integration tests for ContactSelectionRepository."""

from __future__ import annotations

import asyncpg
import pytest

from db.migrate import run_migrations
from selection.repositories.contact_selection_repo import ContactSelectionRepository
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def _set_hot_and_assigned(
    pool: asyncpg.Pool, contact_id: int, telegram_id: int,
) -> None:
    await pool.execute(
        """
        UPDATE call_bot.contacts
        SET status = 'hot', assigned_to = $1, pipeline_added_at = now()
        WHERE id = $2
        """,
        telegram_id,
        contact_id,
    )


class TestHasCandidatesInPipeline:
    async def test_returns_false_without_rows(
        self, test_pool: asyncpg.Pool, cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        repo = ContactSelectionRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is False

    async def test_true_when_hot_contact_assigned(
        self, test_pool: asyncpg.Pool, cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        c = await create_test_contact_pg(test_pool)
        await _set_hot_and_assigned(test_pool, c.id, 12345)

        repo = ContactSelectionRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is True

    async def test_excludes_contacts_without_pipeline_added_at(
        self, test_pool: asyncpg.Pool, cleanup_pg: None,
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

        repo = ContactSelectionRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is False

    async def test_excludes_non_hot_warm_status(
        self, test_pool: asyncpg.Pool, cleanup_pg: None,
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

        repo = ContactSelectionRepository(test_pool)
        assert await repo.has_candidates_in_pipeline(12345) is False
