"""Integration tests for ContactRepository.get_by_id_any (Phase S6 Phase 0).

Verifies:
  * live contact resolves;
  * trashed contact still resolves at the SAME id (id-preservation invariant);
  * non-existent id returns None;
  * candidate_events for a contact_id survive `move_to_trash` (CASCADE was
    dropped, so the event log keeps pointing at the now-archived contact).
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from apps.call_bot.models.contact import Contact  # noqa: E402
from apps.call_bot.repositories.contact_repo import ContactRepository  # noqa: E402
from apps.call_bot.repositories.protocols import ContactByIdAnyReader  # noqa: E402
from db.migrate import run_migrations  # noqa: E402
from tests.conftest import create_test_contact_pg  # noqa: E402


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    """Apply all migrations once per session before the cleanup fixture runs.

    `cleanup_pg` (autouse, function-scoped) deletes from `candidate_events`,
    which only exists after the `potential` namespace migration. Running
    migrations here is idempotent — `run_migrations` skips already-applied
    files. Session-scoped to avoid loop conflicts with the session pool.
    """
    await run_migrations(test_pool)


class TestProtocolImpl:
    def test_implements_by_id_any_reader(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactByIdAnyReader)


class TestGetByIdAny:
    async def test_live_contact_returns_model(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        raw = await create_test_contact_pg(test_pool, name="Alive")

        result = await repo.get_by_id_any(raw.id)

        assert isinstance(result, Contact)
        assert result.id == raw.id
        assert result.name == "Alive"

    async def test_trashed_contact_returns_model_with_same_id(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        raw = await create_test_contact_pg(test_pool, name="Trashee")
        original_id = raw.id

        await repo.move_to_trash(original_id, trash_reason="rejected", trashed_by=42)

        result = await repo.get_by_id_any(original_id)

        assert isinstance(result, Contact)
        assert result.id == original_id, "id MUST survive move_to_trash"
        assert result.name == "Trashee"
        # The trash table doesn't carry these — repository fills with safe defaults.
        assert result.status == "archived"
        assert result.assigned_to is None
        assert result.disposition is None
        assert result.noanswer_streak == 0

    async def test_unknown_id_returns_none(self, repo: ContactRepository) -> None:
        result = await repo.get_by_id_any(999_999_999)

        assert result is None

    async def test_returns_newest_trash_record_on_duplicate_number(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """When a contact number has several archive records, return the newest
        (deterministic, not arbitrary)."""
        number = 777_001
        await test_pool.execute(
            "INSERT INTO call_bot.contacts_trash"
            " (id, name, trash_reason, trashed_by, trashed_at)"
            " VALUES ($1, 'Older', 'rejected', 1, '2026-05-01 10:00+00')",
            number,
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contacts_trash"
            " (id, name, trash_reason, trashed_by, trashed_at)"
            " VALUES ($1, 'Newer', 'wrong_gender', 1, '2026-05-20 10:00+00')",
            number,
        )

        result = await repo.get_by_id_any(number)

        assert result is not None
        assert result.name == "Newer"

    async def test_events_survive_move_to_trash(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """The cardinal Phase S6 Phase 0 guarantee.

        After CASCADE was dropped, moving a contact to trash MUST leave its
        candidate_events rows intact and pointing at the (now preserved) id.
        """
        raw = await create_test_contact_pg(test_pool, name="History Test")
        contact_id = raw.id

        # Insert two events for this contact.
        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
               VALUES ($1, 'added_to_pipeline', '{}'::jsonb, 100),
                      ($1, 'contact_archived', '{}'::jsonb, 100)""",
            contact_id,
        )

        await repo.move_to_trash(contact_id, trash_reason="rejected", trashed_by=100)

        # Events still pointing at the preserved id.
        event_ids = await test_pool.fetch(
            "SELECT event_type FROM call_bot.candidate_events "
            "WHERE contact_id = $1 ORDER BY id",
            contact_id,
        )
        assert [row["event_type"] for row in event_ids] == [
            "added_to_pipeline",
            "contact_archived",
        ]

        # Contact preserved in trash with the same id.
        trash_id = await test_pool.fetchval(
            "SELECT id FROM call_bot.contacts_trash WHERE id = $1",
            contact_id,
        )
        assert trash_id == contact_id

        # And the live table no longer has it.
        live_id = await test_pool.fetchval(
            "SELECT id FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        assert live_id is None
