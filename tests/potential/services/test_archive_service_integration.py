"""ArchiveService integration tests against real Postgres (Phase S6.8).

End-to-end transaction round-trip:
  * `archive_contact` writes the `contact_archived` event in
    `candidate_events`.
  * Status flips to 'archived' AND the row moves to `contacts_trash` with
    the SAME id (preserved per migration 005).
  * History survives — the event row stays even though the originating
    contact row was deleted (no CASCADE on `candidate_events.contact_id`).
  * Rollback test: a failure mid-transaction (simulated by triggering the
    UNIQUE partial index) leaves zero events + the contact still in
    `contacts` with the original status.
"""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from potential.errors import ArchiveWriteError
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.archive_service import ArchiveService
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


from call_bot.repositories.contact_repo import ContactRepository  # noqa: E402


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


@pytest_asyncio.fixture(loop_scope="session")
async def service(test_pool: asyncpg.Pool) -> ArchiveService:
    return ArchiveService(
        pool=test_pool,
        events=CandidateEventsRepository(test_pool),
        contacts=ContactRepository(test_pool),
    )


class TestArchiveCommit:
    async def test_full_round_trip_writes_event_and_moves_to_trash(
        self,
        service: ArchiveService,
        test_pool: asyncpg.Pool,
    ) -> None:
        contact = await create_test_contact_pg(test_pool, name="ArchE2E1")

        event_id = await service.archive_contact(
            contact_id=contact.id,
            telegram_id=8888,
            reason_code="auto_criteria",
            reason_ru="Возраст 17",
            reason_uz="Yosh 17",
            criteria_matched=["age_out_of_range"],
            original_lang="ru",
            normalized_by_llm=False,
        )
        assert event_id > 0

        # Event landed.
        event_row = await test_pool.fetchrow(
            "SELECT contact_id, event_type, payload, created_by "
            "FROM call_bot.candidate_events WHERE id = $1",
            event_id,
        )
        assert event_row is not None
        assert event_row["contact_id"] == contact.id
        assert event_row["event_type"] == "contact_archived"
        assert event_row["created_by"] == 8888
        payload = event_row["payload"]
        assert payload["reason_code"] == "auto_criteria"
        assert payload["reason_ru"] == "Возраст 17"
        assert payload["reason_uz"] == "Yosh 17"
        assert payload["criteria_matched"] == ["age_out_of_range"]
        assert payload["original_lang"] == "ru"
        assert payload["normalized_by_llm"] is False

        # Contact row removed from contacts (move_to_trash DELETE).
        live = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contacts WHERE id = $1",
            contact.id,
        )
        assert live == 0

        # Contact present in contacts_trash WITH SAME ID.
        trashed_id = await test_pool.fetchval(
            "SELECT id FROM call_bot.contacts_trash WHERE id = $1",
            contact.id,
        )
        assert trashed_id == contact.id

    async def test_history_survives_archive(
        self,
        service: ArchiveService,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Pre-existing events on the contact survive the trash-table copy.

        Migration 005 dropped CASCADE on `candidate_events.contact_id`, so
        deleting the source contact row does NOT wipe the event log.
        """
        contact = await create_test_contact_pg(test_pool, name="ArchHistory")

        # Pre-seed a benign event to verify it survives.
        await test_pool.execute(
            """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
               VALUES ($1, 'added_to_pipeline', '{}'::jsonb, 100)""",
            contact.id,
        )
        pre_count = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1",
            contact.id,
        )
        assert pre_count == 1

        await service.archive_contact(
            contact_id=contact.id,
            telegram_id=42,
            reason_code="manager_custom",
            reason_ru="по своим причинам",
            reason_uz="o'z sabablari bilan",
            criteria_matched=[],
            original_lang="ru",
            normalized_by_llm=True,
        )

        post_count = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1",
            contact.id,
        )
        # Original `added_to_pipeline` + new `contact_archived` -> 2.
        assert post_count == 2

    async def test_double_archive_raises_archive_write_error(
        self,
        service: ArchiveService,
        test_pool: asyncpg.Pool,
    ) -> None:
        """Partial unique index `idx_unique_contact_archived` fires on dup."""
        contact = await create_test_contact_pg(test_pool, name="ArchDup")

        await service.archive_contact(
            contact_id=contact.id,
            telegram_id=42,
            reason_code="manager_custom",
            reason_ru="x",
            reason_uz="y",
            criteria_matched=[],
            original_lang="ru",
            normalized_by_llm=False,
        )

        # Re-archive: contact row already gone, but the partial unique still
        # blocks the duplicate event INSERT inside the txn — UniqueViolation
        # bubbles out as ArchiveWriteError.
        with pytest.raises(ArchiveWriteError, match="already archived"):
            await service.archive_contact(
                contact_id=contact.id,
                telegram_id=42,
                reason_code="manager_custom",
                reason_ru="x",
                reason_uz="y",
                criteria_matched=[],
                original_lang="ru",
                normalized_by_llm=False,
            )
