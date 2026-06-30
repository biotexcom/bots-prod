"""Factory fixtures for report-repo DB tests (managers / contacts / events).

The contacts + candidate_events PKs are GENERATED ALWAYS — `make_contact(id=...)`
forces an explicit id via OVERRIDING SYSTEM VALUE so tests can reference girls
by stable ids.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

import asyncpg
import pytest_asyncio

from apps.potential.models.enums import EventType
from db.migrate import run_migrations


@pytest_asyncio.fixture(loop_scope="session")
async def pg_pool(test_pool: asyncpg.Pool, cleanup_pg: None) -> asyncpg.Pool:
    """Clean, migrated session pool for report-repo tests."""
    await run_migrations(test_pool)
    return test_pool


@pytest_asyncio.fixture(loop_scope="session")
async def make_manager(
    test_pool: asyncpg.Pool,
) -> Callable[..., Awaitable[int]]:
    async def _make(
        *,
        telegram_id: int,
        pseudonym: str,
        role: str = "manager",
        is_active: bool = True,
    ) -> int:
        await test_pool.execute(
            """
            INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (telegram_id) DO UPDATE
              SET pseudonym = EXCLUDED.pseudonym, role = EXCLUDED.role,
                  is_active = EXCLUDED.is_active
            """,
            telegram_id,
            pseudonym,
            role,
            is_active,
        )
        return telegram_id

    return _make


@pytest_asyncio.fixture(loop_scope="session")
async def make_contact(
    test_pool: asyncpg.Pool,
) -> Callable[..., Awaitable[int]]:
    async def _make(
        *,
        id: int,  # noqa: A002 — mirrors DB column
        assigned_to: int | None,
        status: str = "hot",
        pipeline_added_at: datetime | None = None,
        name: str | None = None,
        source: str | None = None,
        program_type: str | None = None,
    ) -> int:
        await test_pool.execute(
            """
            INSERT INTO call_bot.contacts
                (id, name, status, assigned_to, source, program_type,
                 pipeline_added_at)
            OVERRIDING SYSTEM VALUE
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            id,
            name,
            status,
            assigned_to,
            source,
            program_type,
            pipeline_added_at,
        )
        return id

    return _make


@pytest_asyncio.fixture(loop_scope="session")
async def make_trash_contact(
    test_pool: asyncpg.Pool,
) -> Callable[..., Awaitable[int]]:
    """An archived girl: moved out of `contacts` into `contacts_trash`. Her
    candidate_events survive (no FK), so the report rebuilds her chain."""

    async def _make(
        *,
        id: int,  # noqa: A002 — mirrors DB column
        name: str | None = None,
        source: str | None = None,
        trash_reason: str = "archived",
        trashed_by: int | None = None,
    ) -> int:
        await test_pool.execute(
            """
            INSERT INTO call_bot.contacts_trash (id, name, source, trash_reason,
                                                 trashed_by)
            VALUES ($1, $2, $3, $4, $5)
            """,
            id,
            name,
            source,
            trash_reason,
            trashed_by,
        )
        return id

    return _make


@pytest_asyncio.fixture(loop_scope="session")
async def add_event(
    test_pool: asyncpg.Pool,
) -> Callable[..., Awaitable[None]]:
    async def _add(
        *,
        contact_id: int,
        event_type: EventType,
        created_at: datetime,
        payload: dict[str, Any] | None = None,
        created_by: int | None = None,
    ) -> None:
        await test_pool.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_at, created_by)
            VALUES ($1, $2, $3, $4, $5)
            """,
            contact_id,
            event_type.value,
            payload or {},
            created_at,
            created_by,
        )

    return _add
