"""DB integration tests for contact disposition repo methods.

Tests apply_disposition() and move_to_trash() RPCs against real local Postgres.
"""

import asyncpg
import pytest

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

from apps.call_bot.repositories.contact_repo import ContactRepository  # noqa: E402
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

    async def test_apply_disposition_does_not_archive_at_5(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """A growing streak must NEVER auto-archive (migration 015 removed it).

        The woman stays in обзвон: status keeps the disposition's own status
        (`called`), never `archived`. The streak still increments — it is now
        harmless metadata.

        The old arm was `noanswer_streak + 1 >= 5`, so it would have flipped
        status at 5 AND every value beyond. We drive the streak one past the
        old boundary (to 6) and assert `called` throughout, pinning "no streak
        value ever flips status" rather than just the single point 5.
        """
        contact = await create_test_contact_pg(test_pool, name="Disposition 3")
        await repo.mark_called(contact.id, "NOANSWER")

        # 6 consecutive missed calls — the old code archived from the 5th on.
        streak = 0
        for _ in range(6):
            streak = await repo.apply_disposition(
                contact.id,
                status="called",
                disposition="no_answer",
                disposition_by=100,
                increment_streak=True,
            )
        assert streak == 6  # counter still climbs (dead metadata)

        updated = await repo.get_by_id(contact.id)
        assert updated.status == "called"  # NOT 'archived' — stays in rotation
        assert updated.noanswer_streak == 6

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

    async def test_move_to_trash_duplicate_contact_id_creates_second_record(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """A contact whose id already exists in contacts_trash must still
        archive — archive is an append-only journal (one contact, many rows).
        Before migration 012 this raised UniqueViolationError (the prod bug)."""
        contact = await create_test_contact_pg(test_pool, name="Collide")
        # Pre-seed a trash row that already occupies this contact's id.
        await test_pool.execute(
            "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by)"
            " VALUES ($1, 'Old', 'rejected', 1)",
            contact.id,
        )

        # Must NOT raise.
        await repo.move_to_trash(
            contact.id, trash_reason="wrong_gender", trashed_by=100
        )

        rows = await test_pool.fetch(
            "SELECT id, trash_reason FROM call_bot.contacts_trash WHERE id = $1",
            contact.id,
        )
        assert len(rows) == 2  # two archive records sharing the same contact number
        assert {r["trash_reason"] for r in rows} == {"rejected", "wrong_gender"}
        # The live contact is deleted.
        assert (
            await test_pool.fetchrow(
                "SELECT id FROM call_bot.contacts WHERE id = $1", contact.id
            )
            is None
        )

    async def test_move_to_trash_links_phones_to_own_surrogate(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Two archive records sharing the same contact number keep their phones
        separated by surrogate trash_id (no cross-linking)."""
        # Live contact with phone P (…101; the mnemonic P/Q letters became digits
        # when lab-one §4.22 walled the column to digits only).
        # (contacts.id is GENERATED ALWAYS — we take
        # whatever id Postgres assigns and reuse it for the pre-seeded record).
        contact = await create_test_contact_pg(test_pool, name="Dup")
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones"
            " (contact_id, phone, country_code, is_primary)"
            " VALUES ($1, '998900000101', 'UZ', true)",
            contact.id,
        )

        # Pre-seed an older trash record sharing the SAME contact number, with
        # its own surrogate and a DIFFERENT phone Q.
        old_trash_id = await test_pool.fetchval(
            "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by)"
            " VALUES ($1, 'Old', 'rejected', 1) RETURNING trash_id",
            contact.id,
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones_trash"
            " (contact_trash_id, phone, country_code, is_primary)"
            " VALUES ($1, '998900000201', 'UZ', true)",
            old_trash_id,
        )

        await repo.move_to_trash(
            contact.id, trash_reason="wrong_gender", trashed_by=100
        )

        # Old record still owns Q; the new record owns P. No mixing.
        old_phones = await test_pool.fetch(
            "SELECT phone FROM call_bot.contact_phones_trash"
            " WHERE contact_trash_id = $1",
            old_trash_id,
        )
        assert [r["phone"] for r in old_phones] == ["998900000201"]
        new_trash_id = await test_pool.fetchval(
            "SELECT trash_id FROM call_bot.contacts_trash"
            " WHERE id = $1 AND trash_reason = 'wrong_gender'",
            contact.id,
        )
        new_phones = await test_pool.fetch(
            "SELECT phone FROM call_bot.contact_phones_trash"
            " WHERE contact_trash_id = $1",
            new_trash_id,
        )
        assert [r["phone"] for r in new_phones] == ["998900000101"]
