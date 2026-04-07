"""Repository test fixtures — uses real test Supabase."""

import pytest
import pytest_asyncio

from supabase import AsyncClient
from tests.visa_bot.conftest import delete_all_visa

pytestmark = pytest.mark.xdist_group("visa_bot_db")


@pytest_asyncio.fixture
async def cleanup_visa_db(supabase: AsyncClient) -> None:
    """Clean all visa_bot test data before and after each test."""
    await delete_all_visa(supabase)
    yield  # type: ignore[misc]
    await delete_all_visa(supabase)


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_visa_db: None) -> None:
    """Auto-apply cleanup to all repo tests."""
