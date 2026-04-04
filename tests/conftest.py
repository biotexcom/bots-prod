"""Root test configuration and shared fixtures for call-bot.

Provides:
- .env.test loading
- Stamina retry disabling
- Supabase client fixture
- Database cleanup fixture
- Test data creation helpers
"""

from pathlib import Path

from dotenv import load_dotenv

# Load .env.test BEFORE any call_bot imports (sets ENV=test)
_env_test_path = Path(__file__).parent.parent / ".env.test"
if _env_test_path.exists():
    load_dotenv(_env_test_path, override=True)

from collections.abc import Iterator  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
import stamina  # noqa: E402

from call_bot.common.constants import DB_SCHEMA  # noqa: E402
from call_bot.models.contact import Contact  # noqa: E402
from libs.config import Settings, get_settings  # noqa: E402
from libs.models.manager import Manager  # noqa: E402
from supabase import AsyncClient, acreate_client  # noqa: E402

# =============================================================================
# BASE FIXTURES
# =============================================================================


@pytest.fixture(autouse=True)
def _disable_retries() -> None:
    """Disable stamina retries in all tests."""
    stamina.set_testing(True)


@pytest.fixture
def _real_stamina() -> Iterator[None]:
    """Re-enable stamina retries for tests that verify retry behavior."""
    stamina.set_testing(False)
    yield
    stamina.set_testing(True)


@pytest.fixture
def settings() -> Settings:
    """Load settings from .env.test."""
    get_settings.cache_clear()
    return get_settings()


@pytest_asyncio.fixture
async def supabase(settings: Settings) -> AsyncClient:
    """Create async Supabase client for tests."""
    return await acreate_client(settings.supabase_url, settings.supabase_key)


# =============================================================================
# CLEANUP
# =============================================================================


async def delete_all(supabase: AsyncClient) -> None:
    """Delete all test data from call_bot schema and public.managers."""
    # Delete contact_phones (FK cascade handles most, but clean orphans)
    await (
        supabase.schema(DB_SCHEMA)
        .table("contact_phones_trash")
        .delete()
        .neq("id", 0)
        .execute()
    )
    await (
        supabase.schema(DB_SCHEMA)
        .table("contact_phones")
        .delete()
        .neq("id", 0)
        .execute()
    )
    await (
        supabase.schema(DB_SCHEMA)
        .table("contacts_trash")
        .delete()
        .neq("id", 0)
        .execute()
    )
    await supabase.schema(DB_SCHEMA).table("contacts").delete().neq("id", 0).execute()
    await supabase.table("managers").delete().neq("id", 0).execute()


@pytest_asyncio.fixture
async def cleanup_db(supabase: AsyncClient):  # type: ignore[no-untyped-def]
    """Clean all test data before and after each test.

    NOT autouse — add to per-directory conftest.py files
    that need database cleanup (repositories/).
    """
    await delete_all(supabase)
    yield
    await delete_all(supabase)


# =============================================================================
# TEST DATA HELPERS
# =============================================================================


async def create_test_contact(
    supabase: AsyncClient,
    phone: str = "+79001234567",
    name: str | None = "Ivanova Anna",
    city: str | None = "Ташкент",
    age: int | None = 28,
    height: int | None = 170,
    weight: int | None = 60,
    children_count: int | None = 1,
    cesarean_count: int | None = 0,
    blood_type: str | None = "II+",
) -> Contact:
    """Create a test contact in call_bot.contacts.

    Returns validated Contact model from Supabase response.
    """
    data: dict[str, Any] = {"phone": phone}
    if name is not None:
        data["name"] = name
    if city is not None:
        data["city"] = city
    if age is not None:
        data["age"] = age
    if height is not None:
        data["height"] = height
    if weight is not None:
        data["weight"] = weight
    if children_count is not None:
        data["children_count"] = children_count
    if cesarean_count is not None:
        data["cesarean_count"] = cesarean_count
    if blood_type is not None:
        data["blood_type"] = blood_type

    response = await supabase.schema(DB_SCHEMA).table("contacts").insert(data).execute()
    return Contact.model_validate(response.data[0])


async def create_test_manager(
    supabase: AsyncClient,
    *,
    telegram_id: int = 111222333,
    name: str = "Test Manager",
    real_name: str | None = None,
    sip_line: str | None = None,
    role: str = "trainee",
    is_active: bool = True,
) -> Manager:
    """Create a test trainee in public.managers."""
    data: dict[str, Any] = {
        "telegram_id": telegram_id,
        "name": name,
        "role": role,
        "is_active": is_active,
    }
    if real_name is not None:
        data["real_name"] = real_name
    if sip_line is not None:
        data["sip_line"] = sip_line
    response = await supabase.table("managers").insert(data).execute()
    return Manager.model_validate(response.data[0])
