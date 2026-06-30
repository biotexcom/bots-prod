"""E2E fixtures for call_bot (обзвон) scenarios.

Mirrors `tests/potential/scenarios/conftest.py`: the dispatcher-boot machinery
lives in the shared `tests/mock_server/e2e_harness.py`; this conftest provides
the call_bot-side `e2e_bot` wrapper, a seeded trainee, and per-test `settings`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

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
    """Boot a real Dispatcher + Dishka container against MockTelegramBot.

    Function-scoped — AsyncMock state must not leak across tests.
    """
    del cleanup_pg  # ordering dependency only
    await run_migrations(test_pool)
    async for mock_bot in build_e2e_bot(test_pool, settings):
        yield mock_bot


@pytest_asyncio.fixture(loop_scope="session")
async def seeded_trainee(test_pool: asyncpg.Pool, cleanup_pg: None):  # type: ignore[no-untyped-def]
    """Insert a test trainee with telegram_id=70_007 (matches e2e_bot user_id).

    receives_ad_leads=True keeps the pre-AD4 behaviour for every E2E scenario:
    the priority batch step runs for this trainee (the badge E2E depends on it).
    """
    del cleanup_pg
    return await create_test_manager_pg(
        test_pool,
        telegram_id=70_007,
        role="trainee",
        pseudonym="E2E Trainee",
        receives_ad_leads=True,
    )


@pytest.fixture
def settings() -> Settings:
    """Per-test settings (overrides root conftest's session-scoped one)."""
    get_settings.cache_clear()
    return get_settings()
