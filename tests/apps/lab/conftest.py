"""Lab test fixtures — real local Postgres via asyncpg.

The lab tables (`lab_sends`/`lab_events`) live in a NEW migration namespace, so
the shared `bots_test` DB only gains them once `run_migrations` has applied the
`lab` namespace. A session-scoped autouse fixture applies migrations idempotently
(advisory-locked, safe across xdist workers). `db_pool` aliases the session pool;
`cleanup_lab` truncates the lab tables FK-first between tests.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Any

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.models.send import LabSend
from db.migrate import run_migrations

pytestmark = pytest.mark.xdist_group("call_bot_db")


@pytest.fixture
def make_lab_send() -> Callable[..., LabSend]:
    """Factory for a LabSend with sensible defaults (no DB)."""

    def _make(
        *,
        send_id: int = 1,
        lab_id: int = 7,
        program: str = "surrogate",
        passport_file_id: str = "passport-file",
        status: str = "announced",
        board_message_id: int | None = 100,
        topic_thread_id: int | None = None,
        snapshot: dict[str, Any] | None = None,
    ) -> LabSend:
        created = datetime(2026, 6, 12, 9, 0, tzinfo=UTC)
        return LabSend.model_validate(
            {
                "id": send_id,
                "lab_id": lab_id,
                "program": program,
                "passport_file_id": passport_file_id,
                "status": status,
                "board_message_id": board_message_id,
                "topic_thread_id": topic_thread_id,
                "snapshot": snapshot or {},
                "created_at": created,
                "last_activity_at": created,
            }
        )

    return _make


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _apply_lab_migrations(test_pool: asyncpg.Pool) -> None:
    """Ensure the lab namespace is migrated into the shared test DB (idempotent)."""
    await run_migrations(test_pool)


@pytest_asyncio.fixture(loop_scope="session")
async def db_pool(test_pool: asyncpg.Pool) -> asyncpg.Pool:
    """Alias of the session asyncpg pool, for lab repo/migration tests."""
    return test_pool


async def _delete_lab_data(pool: asyncpg.Pool) -> None:
    """Delete lab test data in FK-safe order (events reference sends)."""
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM call_bot.lab_intake_queue")
        await conn.execute("DELETE FROM call_bot.lab_events")
        await conn.execute("DELETE FROM call_bot.lab_sends")


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_lab(db_pool: asyncpg.Pool) -> AsyncIterator[None]:
    """Clean lab tables before and after each test."""
    await _delete_lab_data(db_pool)
    yield
    await _delete_lab_data(db_pool)
