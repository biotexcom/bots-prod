"""E2E fixtures for QA-assistant scenarios — thin wrapper over the shared
dispatcher-boot harness (tests/mock_server/e2e_harness.py, testing.md §18)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from libs.config import Settings, get_settings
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


@pytest.fixture
def settings() -> Settings:
    """Per-test settings (overrides root conftest's session-scoped one)."""
    get_settings.cache_clear()
    return get_settings()
