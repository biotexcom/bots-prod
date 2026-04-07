"""DB integration tests for contact disposition repo methods.

Tests apply_disposition() and move_to_trash() RPCs against real local Postgres.
"""

import asyncpg
import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

from call_bot.repositories.contact_repo import ContactRepository  # noqa: E402
from tests.conftest import create_test_contact_pg  # noqa: E402


class TestApplyDisposition:
    """Tests for ContactRepository.apply_disposition() RPC."""

    async def test_apply_disposition_sets_fields(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Insert contact, apply disposition, verify fields."""
        contact = await create_test_contact_pg(test_pool, name="Disposition 1")
        # Mark as called first (status check constraint requires valid transition)
        await repo.mark_called(contact.id, "ANSWER")

        streak = await repo.apply_disposition(
            contact.id,
            status="hot",
            disposition="wants_program",
            disposition_by=100,
        )

        assert streak == 0  # no increment/reset, stays at default 0
        updated = await repo.get_by_id(contact.id)
        assert updated.status == "hot"
        assert updated.disposition == "wants_program"
        assert updated.disposition_by == 100
        assert updated.disposition_at is not None

    async def test_apply_disposition_increments_streak(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Call twice with increment, verify streak=2."""
        contact = await create_test_contact_pg(test_pool, name="Disposition 2")
        await repo.mark_called(contact.id, "NOANSWER")

        streak1 = await repo.apply_disposition(
            contact.id,
            status="called",
            disposition="no_answer",
            disposition_by=100,
            increment_streak=True,
        )
        assert streak1 == 1

        streak2 = await repo.apply_disposition(
            contact.id,
            status="called",
            disposition="no_answer",
            disposition_by=100,
            increment_streak=True,
        )
        assert streak2 == 2

        updated = await repo.get_by_id(contact.id)
        assert updated.noanswer_streak == 2

    async def test_apply_disposition_auto_archives_at_5(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Start at streak=4, increment once (makes 5), verify status='archived'."""
        contact = await create_test_contact_pg(test_pool, name="Disposition 3")
        await repo.mark_called(contact.id, "NOANSWER")

        # Set streak to 4 by calling 4 times with increment
        for _ in range(4):
            await repo.apply_disposition(
                contact.id,
                status="called",
                disposition="no_answer",
                disposition_by=100,
                increment_streak=True,
            )

        # 5th call triggers auto-archive
        streak = await repo.apply_disposition(
            contact.id,
            status="called",
            disposition="no_answer",
            disposition_by=100,
            increment_streak=True,
        )
        assert streak == 5

        updated = await repo.get_by_id(contact.id)
        assert updated.status == "archived"

    async def test_apply_disposition_resets_streak(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Set streak to 3, call with reset, verify streak=0."""
        contact = await create_test_contact_pg(test_pool, name="Disposition 4")
        await repo.mark_called(contact.id, "NOANSWER")

        # Build up streak to 3
        for _ in range(3):
            await repo.apply_disposition(
                contact.id,
                status="called",
                disposition="no_answer",
                disposition_by=100,
                increment_streak=True,
            )

        pre = await repo.get_by_id(contact.id)
        assert pre.noanswer_streak == 3

        # Reset streak
        streak = await repo.apply_disposition(
            contact.id,
            status="hot",
            disposition="wants_program",
            disposition_by=100,
            reset_streak=True,
        )
        assert streak == 0

        updated = await repo.get_by_id(contact.id)
        assert updated.noanswer_streak == 0


class TestMoveToTrash:
    """Tests for ContactRepository.move_to_trash() RPC."""

    async def test_move_to_trash_deletes_and_inserts(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Insert contact, trash it, verify deleted + in trash table."""
        contact = await create_test_contact_pg(
            test_pool,
            name="Trash Test",
        )
        await repo.mark_called(contact.id, "ANSWER")

        await repo.move_to_trash(
            contact.id,
            trash_reason="rejected",
            trashed_by=100,
        )

        # Contact should be deleted from contacts
        row = await test_pool.fetchrow(
            "SELECT id FROM call_bot.contacts WHERE id = $1", contact.id
        )
        assert row is None

        # Should exist in contacts_trash with correct fields
        trash_row = await test_pool.fetchrow(
            "SELECT * FROM call_bot.contacts_trash WHERE name = $1", "Trash Test"
        )
        assert trash_row is not None
        assert trash_row["name"] == "Trash Test"
        assert trash_row["trash_reason"] == "rejected"
        assert trash_row["trashed_by"] == 100
        assert trash_row["last_call_status"] == "ANSWER"
        assert trash_row["trashed_at"] is not None
