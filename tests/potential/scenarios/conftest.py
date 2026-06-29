"""Shared E2E fixtures for Phase S8 scenarios.

The dispatcher-boot machinery lives in `tests/mock_server/e2e_harness.py`
(shared with call_bot scenarios per testing.md §17). This conftest provides
the potential-side fixtures: `e2e_bot` (thin wrapper over the harness),
`seeded_trainee`, `seeded_contacts_factory`, and per-test `settings`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from libs.core.config import Settings, get_settings
from tests.conftest import create_test_contact_pg, create_test_manager_pg
from tests.mock_server import MockTelegramBot
from tests.mock_server.e2e_harness import build_e2e_bot


@pytest_asyncio.fixture(loop_scope="session")
async def e2e_bot(
    test_pool: asyncpg.Pool, cleanup_pg: None, settings: Settings
) -> AsyncIterator[MockTelegramBot]:
    """Boot a real Dispatcher + Dishka container against MockTelegramBot.

    PM-S8-19: function-scoped (default). DO NOT promote to session — AsyncMock
    state would leak across tests.
    """
    del cleanup_pg  # ordering dependency only
    await run_migrations(test_pool)
    async for mock_bot in build_e2e_bot(test_pool, settings):
        yield mock_bot


@pytest_asyncio.fixture(loop_scope="session")
async def seeded_trainee(test_pool: asyncpg.Pool, cleanup_pg: None):  # type: ignore[no-untyped-def]
    """Insert a test trainee with telegram_id=70_007 (matches e2e_bot user_id)."""
    del cleanup_pg
    return await create_test_manager_pg(
        test_pool, telegram_id=70_007, role="trainee", pseudonym="E2E Trainee"
    )


@pytest_asyncio.fixture(loop_scope="session")
async def seeded_contacts_factory(  # type: ignore[no-untyped-def]
    test_pool: asyncpg.Pool,
):
    """Factory: `await seeded_contacts_factory(count=N, **overrides)`."""

    async def _make(count: int = 1, **overrides: Any) -> list[Any]:
        return [
            await create_test_contact_pg(test_pool, **overrides) for _ in range(count)
        ]

    return _make


@pytest.fixture
def settings() -> Settings:
    """Per-test settings (overrides root conftest's session-scoped one)."""
    get_settings.cache_clear()
    return get_settings()
