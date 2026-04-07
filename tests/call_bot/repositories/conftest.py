"""Repository test fixtures — uses real local Postgres via asyncpg."""

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.contact_repo import ContactRepository

pytestmark = pytest.mark.xdist_group("db")


@pytest_asyncio.fixture
async def repo(test_pool: asyncpg.Pool) -> ContactRepository:
    """Create ContactRepository with test asyncpg pool."""
    return ContactRepository(test_pool)


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_pg: None) -> None:
    """Auto-apply cleanup_pg to all repo tests."""
