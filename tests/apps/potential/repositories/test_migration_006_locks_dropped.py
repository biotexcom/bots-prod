"""Verify potential/006: the four one-decision-per-life indexes are gone."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

_DROPPED = (
    "idx_unique_contact_joined_program",
    "idx_unique_contact_archived",
    "idx_unique_contact_not_joined_program",
    "idx_unique_contact_returned_to_queue",
)


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def test_the_four_one_per_life_indexes_are_dropped(
    test_pool: asyncpg.Pool,
) -> None:
    rows = await test_pool.fetch(
        "SELECT indexname FROM pg_indexes WHERE schemaname = 'call_bot'"
    )
    names = {r["indexname"] for r in rows}

    assert not names & set(_DROPPED)


async def test_a_second_return_event_is_now_accepted_by_the_database(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # The wall Zamira (contact 3446) would have hit on her third lap.
    contact_id = await test_pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('Z','hot') RETURNING id"
    )
    for _ in range(2):
        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
                   (contact_id, event_type, payload, created_by)
               VALUES ($1, 'contact_returned_to_queue', '{}'::jsonb, NULL)""",
            contact_id,
        )

    written = await test_pool.fetchval(
        """SELECT count(*) FROM call_bot.candidate_events
           WHERE contact_id = $1 AND event_type = 'contact_returned_to_queue'""",
        contact_id,
    )
    assert written == 2
