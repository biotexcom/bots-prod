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

import os  # noqa: E402
from collections.abc import AsyncIterator, Iterator  # noqa: E402
from typing import Any  # noqa: E402

import asyncpg  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
import stamina  # noqa: E402

from call_bot.models.contact import Contact  # noqa: E402
from libs.config import Settings, get_settings  # noqa: E402
from libs.models.manager import Manager  # noqa: E402

# Supabase — lazy import inside fixtures (avoids loading SDK for call_bot-only test runs)
# Usage: `from supabase import AsyncClient, acreate_client` inside fixture body

# =============================================================================
# BASE FIXTURES
# =============================================================================


@pytest.fixture(autouse=True)
def _disable_retries() -> None:
    """Disable stamina retries in all tests."""
    stamina.set_testing(True)


@pytest.fixture(autouse=True)
def _reset_lang() -> Iterator[None]:
    """Reset language ContextVar to 'ru' before each test."""
    from libs.i18n import _lang_var

    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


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
async def supabase(settings: Settings):  # type: ignore[no-untyped-def]
    """Create async Supabase client for tests (visa_bot only)."""
    from supabase import acreate_client

    return await acreate_client(settings.supabase_url, settings.supabase_key)


# =============================================================================
# CLEANUP
# =============================================================================


async def delete_all(supabase: Any) -> None:
    """Delete all test data from call_bot schema and public.managers."""
    from call_bot.common.constants import DB_SCHEMA

    # Delete contact_phones (FK cascade handles most, but clean orphans)
    await (
        supabase.schema(DB_SCHEMA)        .table("contact_phones_trash")
        .delete()
        .neq("id", 0)
        .execute()
    )
    await (
        supabase.schema(DB_SCHEMA)        .table("contact_phones")
        .delete()
        .neq("id", 0)
        .execute()
    )
    await (
        supabase.schema(DB_SCHEMA)        .table("contacts_trash")
        .delete()
        .neq("id", 0)
        .execute()
    )
    await supabase.schema(DB_SCHEMA).table("contacts").delete().neq("id", 0).execute()
    await supabase.table("managers").delete().neq("id", 0).execute()

@pytest_asyncio.fixture
async def cleanup_db(supabase: Any):  # type: ignore[no-untyped-def]
    """Clean all test data before and after each test.

    NOT autouse — add to per-directory conftest.py files
    that need database cleanup (repositories/).
    """
    await delete_all(supabase)
    yield
    await delete_all(supabase)


# =============================================================================
# ASYNCPG POOL (call_bot — local Postgres)
# =============================================================================


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def test_pool() -> AsyncIterator[asyncpg.Pool]:
    """Session-wide asyncpg pool for call_bot DB tests."""
    dsn = os.environ.get("DATABASE_TEST_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_URL not set")
    pool = await asyncpg.create_pool(
        dsn=dsn, min_size=2, max_size=5, command_timeout=10,
    )
    yield pool
    await pool.close()


async def delete_call_bot_data(pool: asyncpg.Pool) -> None:
    """Delete all call_bot test data in FK-safe order."""
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM call_bot.contact_phones_trash")
        await conn.execute("DELETE FROM call_bot.contact_phones")
        await conn.execute("DELETE FROM call_bot.contacts_trash")
        await conn.execute("DELETE FROM call_bot.contacts")
        await conn.execute("DELETE FROM call_bot.managers")


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_pg(test_pool: asyncpg.Pool):
    """Clean call_bot tables before and after each test (asyncpg)."""
    await delete_call_bot_data(test_pool)
    yield
    await delete_call_bot_data(test_pool)


# =============================================================================
# TEST DATA HELPERS
# =============================================================================


async def create_test_contact(
    supabase: Any,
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
    data: dict[str, Any] = {}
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

    from call_bot.common.constants import DB_SCHEMA

    response = await supabase.schema(DB_SCHEMA).table("contacts").insert(data).execute()
    return Contact.model_validate(response.data[0])


async def create_test_manager(
    supabase: Any,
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


# =============================================================================
# ASYNCPG TEST DATA HELPERS
# =============================================================================


async def create_test_contact_pg(
    pool: asyncpg.Pool,
    name: str | None = "Ivanova Anna",
    city: str | None = "Ташкент",
    age: int | None = 28,
    height: int | None = 170,
    weight: int | None = 60,
    children_count: int | None = 1,
    cesarean_count: int | None = 0,
    blood_type: str | None = "II+",
) -> Contact:
    """Create a test contact via asyncpg. Returns Contact model."""
    row = await pool.fetchrow(
        """INSERT INTO call_bot.contacts
           (name, city, age, height, weight, children_count, cesarean_count, blood_type)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
           RETURNING *""",
        name, city, age, height, weight, children_count, cesarean_count, blood_type,
    )
    return Contact.model_validate(dict(row))


async def create_test_manager_pg(
    pool: asyncpg.Pool,
    *,
    telegram_id: int = 111222333,
    pseudonym: str = "Test Manager",
    real_name: str | None = None,
    sip_line: str | None = None,
    role: str = "trainee",
    is_active: bool = True,
) -> Manager:
    """Create a test manager in call_bot.managers via asyncpg."""
    row = await pool.fetchrow(
        """INSERT INTO call_bot.managers
           (telegram_id, pseudonym, real_name, sip_line, role, is_active)
           VALUES ($1, $2, $3, $4, $5, $6)
           RETURNING *""",
        telegram_id, pseudonym, real_name, sip_line, role, is_active,
    )
    return Manager.model_validate(dict(row))
