"""Integration tests for the partial unique indexes (Phase S6 Phase 6/8).

`db/migrations/potential/002_unique_finalization.sql` ships:
  * `idx_unique_contact_joined_program` -- one CONTACT_JOINED_PROGRAM per contact.
  * `idx_unique_contact_archived` -- one CONTACT_ARCHIVED per contact.

Both are partial unique indexes (`WHERE event_type = ...`) so other event
types can repeat freely. Verifies:
  * Second insert of the SAME finalization event raises
    `asyncpg.UniqueViolationError`.
  * A different `contact_id` is unaffected.
  * Other event_types (e.g. ACTION_SCHEDULED) can repeat for the same contact.
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_pg: None) -> None:
    """Auto-clean DB before/after each test."""


async def _insert_event(
    pool: asyncpg.Pool,
    *,
    contact_id: int,
    event_type: str,
) -> int:
    eid: int = await pool.fetchval(
        """INSERT INTO call_bot.candidate_events
           (contact_id, event_type, payload, created_by)
           VALUES ($1, $2, '{}'::jsonb, NULL)
           RETURNING id""",
        contact_id,
        event_type,
    )
    return eid


class TestJoinedProgramIndex:
    async def test_index_exists(self, test_pool: asyncpg.Pool) -> None:
        rows = await test_pool.fetch(
            """SELECT indexname FROM pg_indexes
               WHERE schemaname = 'call_bot'
                 AND tablename = 'candidate_events'""",
        )
        names = {r["indexname"] for r in rows}
        assert "idx_unique_contact_joined_program" in names
        assert "idx_unique_contact_archived" in names

    async def test_second_joined_event_blocked(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="JoinDup")

        await _insert_event(
            test_pool,
            contact_id=contact.id,
            event_type="contact_joined_program",
        )
        with pytest.raises(asyncpg.UniqueViolationError):
            await _insert_event(
                test_pool,
                contact_id=contact.id,
                event_type="contact_joined_program",
            )

    async def test_second_archived_event_blocked(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="ArchDup")

        await _insert_event(
            test_pool,
            contact_id=contact.id,
            event_type="contact_archived",
        )
        with pytest.raises(asyncpg.UniqueViolationError):
            await _insert_event(
                test_pool,
                contact_id=contact.id,
                event_type="contact_archived",
            )

    async def test_different_contact_not_blocked(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        a = await create_test_contact_pg(test_pool, name="JoinA")
        b = await create_test_contact_pg(test_pool, name="JoinB")

        await _insert_event(
            test_pool,
            contact_id=a.id,
            event_type="contact_joined_program",
        )
        # Different contact -> no conflict.
        eid_b = await _insert_event(
            test_pool,
            contact_id=b.id,
            event_type="contact_joined_program",
        )
        assert eid_b > 0

    async def test_other_event_types_repeat_freely(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        """The partial WHERE clause keeps non-finalization events unconstrained."""
        contact = await create_test_contact_pg(test_pool, name="RepeatOk")

        eid1 = await _insert_event(
            test_pool,
            contact_id=contact.id,
            event_type="action_scheduled",
        )
        eid2 = await _insert_event(
            test_pool,
            contact_id=contact.id,
            event_type="action_scheduled",
        )
        assert eid1 != eid2
