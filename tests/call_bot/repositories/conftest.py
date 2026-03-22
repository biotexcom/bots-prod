"""Repository test fixtures -- uses real test Supabase."""

import pytest
import pytest_asyncio

from call_bot.repositories.contact_repo import ContactRepository
from supabase import AsyncClient

# All DB tests run in one xdist worker to avoid parallel cleanup conflicts
pytestmark = pytest.mark.xdist_group("db")


@pytest_asyncio.fixture
async def repo(supabase: AsyncClient) -> ContactRepository:
    """Create ContactRepository with test Supabase client."""
    return ContactRepository(supabase)


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_db: None) -> None:
    """Auto-apply cleanup_db to all repo tests."""
