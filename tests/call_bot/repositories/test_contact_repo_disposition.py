"""DB integration tests for contact disposition repo methods.

Tests apply_disposition() and move_to_trash() RPCs against real test Supabase.
"""

import pytest

from call_bot.common.constants import DB_SCHEMA
from call_bot.repositories.contact_repo import ContactRepository
from supabase import AsyncClient
from tests.conftest import create_test_contact

pytestmark = pytest.mark.xdist_group("db")


class TestApplyDisposition:
    """Tests for ContactRepository.apply_disposition() RPC."""

    async def test_apply_disposition_sets_fields(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        """Insert contact, apply disposition, verify fields."""
        contact = await create_test_contact(supabase, phone="+79090000001")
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
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        """Call twice with increment, verify streak=2."""
        contact = await create_test_contact(supabase, phone="+79090000002")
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
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        """Start at streak=4, increment once (makes 5), verify status='archived'."""
        contact = await create_test_contact(supabase, phone="+79090000003")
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
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        """Set streak to 3, call with reset, verify streak=0."""
        contact = await create_test_contact(supabase, phone="+79090000004")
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
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        """Insert contact, trash it, verify deleted + in trash table."""
        contact = await create_test_contact(
            supabase,
            phone="+79090000010",
            name="Trash Test",
        )
        await repo.mark_called(contact.id, "ANSWER")

        await repo.move_to_trash(
            contact.id,
            trash_reason="rejected",
            trashed_by=100,
        )

        # Contact should be deleted from contacts
        response = (
            await supabase.schema(DB_SCHEMA)
            .table("contacts")
            .select("id")
            .eq("id", contact.id)
            .execute()
        )
        assert response.data == []

        # Should exist in contacts_trash with correct fields
        trash_response = (
            await supabase.schema(DB_SCHEMA)
            .table("contacts_trash")
            .select("*")
            .eq("phone", "+79090000010")
            .execute()
        )
        assert len(trash_response.data) == 1
        row = trash_response.data[0]
        assert row["phone"] == "+79090000010"
        assert row["name"] == "Trash Test"
        assert row["trash_reason"] == "rejected"
        assert row["trashed_by"] == 100
        assert row["last_call_status"] == "ANSWER"
        assert row["trashed_at"] is not None
