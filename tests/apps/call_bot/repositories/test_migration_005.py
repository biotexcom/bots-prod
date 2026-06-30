"""Verify Phase S6 Phase 0 archive-architecture migration (005).

Checks the schema invariants:
  * candidate_events.contact_id has NO foreign-key constraint;
  * contacts_trash.id is no longer an IDENTITY column;
  * idx_events_finalized partial index exists;
  * assign_batch skips contacts with finalization events.
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from apps.call_bot.repositories.contact_repo import ContactRepository  # noqa: E402
from db.migrate import run_migrations  # noqa: E402
from tests.conftest import create_test_contact_pg  # noqa: E402


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    """Idempotent — already-applied migrations are skipped. Session-scoped
    to share the loop with the session-scoped test_pool fixture.
    """
    await run_migrations(test_pool)


class TestSchemaInvariants:
    async def test_candidate_events_has_no_fk(self, test_pool: asyncpg.Pool) -> None:
        """The CASCADE FK on contact_id was dropped; no replacement FK added."""
        rows = await test_pool.fetch(
            """
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'call_bot.candidate_events'::regclass
              AND contype = 'f'
            """
        )
        assert rows == [], (
            f"candidate_events should have no foreign keys after migration 005, "
            f"got: {[r['conname'] for r in rows]}"
        )

    async def test_contacts_trash_id_has_no_identity(
        self, test_pool: asyncpg.Pool
    ) -> None:
        """The IDENTITY was dropped so move_to_trash can pass id explicitly."""
        is_identity = await test_pool.fetchval(
            """
            SELECT is_identity
            FROM information_schema.columns
            WHERE table_schema = 'call_bot'
              AND table_name = 'contacts_trash'
              AND column_name = 'id'
            """
        )
        assert is_identity == "NO", (
            "contacts_trash.id should not be an IDENTITY column, "
            f"got is_identity={is_identity!r}"
        )

    async def test_idx_events_finalized_exists(self, test_pool: asyncpg.Pool) -> None:
        rows = await test_pool.fetch(
            """
            SELECT indexname FROM pg_indexes
            WHERE schemaname = 'call_bot' AND tablename = 'candidate_events'
            """
        )
        names = {r["indexname"] for r in rows}
        assert "idx_events_finalized" in names, (
            f"idx_events_finalized missing; have: {sorted(names)}"
        )


class TestAssignBatchExcludesFinalized:
    async def test_archived_contact_is_not_assigned(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """A `contact_archived` event must exclude the contact from assign_batch."""
        # Two contacts: one fresh + one with an archived event.
        clean = await create_test_contact_pg(test_pool, name="Fresh")
        finalized = await create_test_contact_pg(test_pool, name="Finalized")

        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
               VALUES ($1, 'contact_archived', '{}'::jsonb, 100)""",
            finalized.id,
        )

        assigned = await repo.assign_batch(telegram_id=42, count=10, after_id=0)
        assigned_ids = {c.id for c in assigned}

        assert clean.id in assigned_ids
        assert finalized.id not in assigned_ids, (
            "Contact with contact_archived event must be excluded by assign_batch"
        )

    async def test_joined_program_is_not_assigned(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        finalized = await create_test_contact_pg(test_pool, name="JoinedProgram")
        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
               VALUES ($1, 'contact_joined_program', '{}'::jsonb, 100)""",
            finalized.id,
        )

        assigned = await repo.assign_batch(telegram_id=43, count=10, after_id=0)

        assert finalized.id not in {c.id for c in assigned}

    async def test_not_joined_program_is_not_assigned(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        finalized = await create_test_contact_pg(test_pool, name="NotJoined")
        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
               VALUES ($1, 'contact_not_joined_program', '{}'::jsonb, 100)""",
            finalized.id,
        )

        assigned = await repo.assign_batch(telegram_id=44, count=10, after_id=0)

        assert finalized.id not in {c.id for c in assigned}

    async def test_unrelated_event_does_not_block_assignment(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Only the three finalization events filter the contact out."""
        contact = await create_test_contact_pg(test_pool, name="WithEvent")
        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
               VALUES ($1, 'added_to_pipeline', '{}'::jsonb, 100)""",
            contact.id,
        )

        assigned = await repo.assign_batch(telegram_id=45, count=10, after_id=0)

        assert contact.id in {c.id for c in assigned}
