"""Fixtures for libs repository tests -- uses real test Supabase."""

import pytest


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_db: None) -> None:
    """Auto-apply cleanup_db to all libs repository tests."""
