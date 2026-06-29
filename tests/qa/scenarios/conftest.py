"""E2E fixtures for QA-assistant scenarios — thin wrapper over the shared
dispatcher-boot harness (tests/mock_server/e2e_harness.py, testing.md §18)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from libs.core.config import Settings, get_settings
from tests.conftest import create_test_manager_pg
from tests.mock_server import MockTelegramBot
from tests.mock_server.e2e_harness import build_e2e_bot


@pytest_asyncio.fixture(loop_scope="session")
async def e2e_bot(
    test_pool: asyncpg.Pool, cleanup_pg: None, settings: Settings
) -> AsyncIterator[MockTelegramBot]:
    del cleanup_pg  # ordering dependency only
    await run_migrations(test_pool)
    async for mock_bot in build_e2e_bot(test_pool, settings):
        yield mock_bot


@pytest_asyncio.fixture(loop_scope="session")
async def seeded_trainee(test_pool: asyncpg.Pool, cleanup_pg: None) -> Any:
    """Insert a test trainee with telegram_id=70_007 (matches e2e_bot user_id)."""
    del cleanup_pg
    return await create_test_manager_pg(
        test_pool, telegram_id=70_007, role="trainee", pseudonym="QA E2E Trainee"
    )


@pytest_asyncio.fixture(loop_scope="session")
async def seed_owner(test_pool: asyncpg.Pool, cleanup_pg: None) -> Any:
    """Owner row at telegram_id=70_007 (the e2e_bot user) — NO pipeline girls."""
    del cleanup_pg
    return await create_test_manager_pg(
        test_pool, telegram_id=70_007, role="owner", pseudonym="Owner"
    )


@pytest_asyncio.fixture(loop_scope="session")
async def seed_owner_with_girls(test_pool: asyncpg.Pool, cleanup_pg: None) -> Any:
    """Owner (70_007) + a manager Сабина with one HOT pipeline girl, so the
    report is non-empty."""
    del cleanup_pg
    await create_test_manager_pg(
        test_pool, telegram_id=70_007, role="owner", pseudonym="Owner"
    )
    await create_test_manager_pg(
        test_pool, telegram_id=80_001, role="manager", pseudonym="Сабина"
    )
    cid = await test_pool.fetchval(
        """INSERT INTO call_bot.contacts
               (name, status, assigned_to, pipeline_added_at, program_type)
           VALUES ($1, 'hot', $2, now(), 'surrogate') RETURNING id""",
        "Лола",
        80_001,
    )
    await test_pool.execute(
        """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_at)
           VALUES ($1, 'added_to_pipeline', $2, now())""",
        cid,
        {"disposition": "wants_program"},
    )
    return cid


@pytest.fixture
def settings() -> Settings:
    """Per-test settings (overrides root conftest's session-scoped one)."""
    get_settings.cache_clear()
    return get_settings()
