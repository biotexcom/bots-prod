"""Shared room fixtures.

`rooms` and `room_messages` share one worker database, so the cleanup order is
not cosmetic: deleting a room whose feed rows still exist is a foreign-key
violation, and the two test modules land on the same worker often enough that
getting this wrong shows up as a random red rather than a reliable one.
"""

from __future__ import annotations

import asyncpg
import pytest_asyncio


async def wipe_rooms(pool: asyncpg.Pool) -> None:
    """Empty the room tables, children first."""
    await pool.execute("DELETE FROM call_bot.room_messages")
    await pool.execute("DELETE FROM call_bot.rooms")


@pytest_asyncio.fixture(loop_scope="session")
async def clean_rooms(test_pool: asyncpg.Pool) -> None:
    """A room table with nothing in it, and no orphan feed rows behind it."""
    await wipe_rooms(test_pool)
