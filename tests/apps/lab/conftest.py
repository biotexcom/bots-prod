"""Lab test fixtures — real local Postgres via asyncpg.

The lab tables (`lab_sends`/`lab_events`) live in the `lab` migration namespace,
which every per-worker DB already carries (cloned from the pre-migrated template
— see `tests/conftest.py::worker_db_url`). `db_pool` aliases the session pool;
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

# Factory defaults (defaults-dict style keeps the factory under the 8-arg cap;
# the unknown-field check preserves the typo protection named kwargs gave).
_SEND_DEFAULTS: dict[str, Any] = {
    "send_id": 1,
    "lab_id": 7,
    "program": "surrogate",
    "passport_file_id": "passport-file",
    "status": "announced",
    "board_message_id": 100,
    "topic_thread_id": None,
    "snapshot": None,
    "contact_id": None,
    "appointment_date": None,
    "note_uz": None,
}


@pytest.fixture
def make_lab_send() -> Callable[..., LabSend]:
    """Factory for a LabSend with sensible defaults (no DB)."""

    def _make(**overrides: Any) -> LabSend:
        unknown = set(overrides) - set(_SEND_DEFAULTS)
        if unknown:
            raise TypeError(f"unknown LabSend factory fields: {sorted(unknown)}")
        vals = {**_SEND_DEFAULTS, **overrides}
        created = datetime(2026, 6, 12, 9, 0, tzinfo=UTC)
        return LabSend.model_validate(
            {
                "id": vals["send_id"],
                "lab_id": vals["lab_id"],
                "program": vals["program"],
                "passport_file_id": vals["passport_file_id"],
                "status": vals["status"],
                "board_message_id": vals["board_message_id"],
                "topic_thread_id": vals["topic_thread_id"],
                "snapshot": vals["snapshot"] or {},
                "contact_id": vals["contact_id"],
                "appointment_date": vals["appointment_date"],
                "note_uz": vals["note_uz"],
                "created_at": created,
                "last_activity_at": created,
            }
        )

    return _make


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
