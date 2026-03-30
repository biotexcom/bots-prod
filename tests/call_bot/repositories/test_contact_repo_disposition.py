"""DB integration tests for contact disposition repo methods.

NOTE: These tests require the contact_funnel migration to be applied.
They will be run after Task 11 applies migrations.
"""

import pytest

pytestmark = pytest.mark.xdist_group("db")


class TestApplyDisposition:
    """Tests for ContactRepository.apply_disposition() RPC."""

    async def test_apply_disposition_sets_fields(self, supabase) -> None:
        """Insert contact, apply disposition, verify fields."""
        pytest.skip("Requires contact_funnel migration — run after Task 11")

    async def test_apply_disposition_increments_streak(self, supabase) -> None:
        """Call twice with increment, verify streak=2."""
        pytest.skip("Requires contact_funnel migration — run after Task 11")

    async def test_apply_disposition_auto_archives_at_5(self, supabase) -> None:
        """Call 5 times with increment, verify status='archived'."""
        pytest.skip("Requires contact_funnel migration — run after Task 11")

    async def test_apply_disposition_resets_streak(self, supabase) -> None:
        """Set streak to 3, call with reset, verify streak=0."""
        pytest.skip("Requires contact_funnel migration — run after Task 11")


class TestMoveToTrash:
    """Tests for ContactRepository.move_to_trash() RPC."""

    async def test_move_to_trash_deletes_and_inserts(self, supabase) -> None:
        """Insert contact, trash it, verify deleted + in trash table."""
        pytest.skip("Requires contact_funnel migration — run after Task 11")
