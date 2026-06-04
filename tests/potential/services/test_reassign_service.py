"""Tests for ReassignService."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest

from potential.errors import ReassignTargetMissingError, ReassignWriteError
from potential.services.list_cache import ListRowCache
from potential.services.reassign_service import ReassignService


@pytest.mark.asyncio
async def test_reassign_updates_db_and_writes_event() -> None:
    mock_conn = AsyncMock()

    @asynccontextmanager
    async def fake_acquire() -> AsyncIterator[AsyncMock]:
        yield mock_conn

    @asynccontextmanager
    async def fake_transaction() -> AsyncIterator[None]:
        yield

    mock_conn.transaction = fake_transaction

    mock_pool = MagicMock()
    mock_pool.acquire = fake_acquire

    mock_manager_repo = AsyncMock()
    manager = MagicMock()
    manager.pseudonym = "Мавлуда"
    mock_manager_repo.get_by_telegram_id.return_value = manager

    svc = ReassignService(mock_pool, mock_manager_repo, ListRowCache())
    name = await svc.reassign(
        contact_id=100,
        from_manager_id=1,
        to_manager_id=2,
    )

    assert name == "Мавлуда"
    assert mock_conn.execute.call_count == 2
    update_call = mock_conn.execute.call_args_list[0]
    assert "UPDATE call_bot.contacts" in update_call.args[0]
    assert update_call.args[1] == 2
    assert update_call.args[2] == 100
    insert_call = mock_conn.execute.call_args_list[1]
    assert "candidate_events" in insert_call.args[0]
    assert "contact_reassigned" in insert_call.args[0]


@pytest.mark.asyncio
async def test_reassign_busts_both_trainee_caches() -> None:
    mock_conn = AsyncMock()

    @asynccontextmanager
    async def fake_acquire() -> AsyncIterator[AsyncMock]:
        yield mock_conn

    @asynccontextmanager
    async def fake_transaction() -> AsyncIterator[None]:
        yield

    mock_conn.transaction = fake_transaction
    mock_pool = MagicMock()
    mock_pool.acquire = fake_acquire

    mock_manager_repo = AsyncMock()
    manager = MagicMock()
    manager.pseudonym = "Мавлуда"
    mock_manager_repo.get_by_telegram_id.return_value = manager

    cache = ListRowCache()
    cache.set(1, [])  # from_manager stale entry
    cache.set(2, [])  # to_manager stale entry
    svc = ReassignService(mock_pool, mock_manager_repo, cache)

    await svc.reassign(contact_id=100, from_manager_id=1, to_manager_id=2)

    assert cache.get(1) is None
    assert cache.get(2) is None


@pytest.mark.asyncio
async def test_reassign_unknown_manager_raises() -> None:
    mock_pool = MagicMock()
    mock_manager_repo = AsyncMock()
    mock_manager_repo.get_by_telegram_id.return_value = None

    svc = ReassignService(mock_pool, mock_manager_repo, ListRowCache())
    with pytest.raises(ReassignTargetMissingError, match="not found"):
        await svc.reassign(
            contact_id=100,
            from_manager_id=1,
            to_manager_id=999,
        )


@pytest.mark.asyncio
async def test_reassign_wraps_db_error_as_reassign_write_error() -> None:
    import asyncpg

    mock_conn = AsyncMock()
    mock_conn.execute.side_effect = asyncpg.PostgresError("boom")

    @asynccontextmanager
    async def fake_acquire() -> AsyncIterator[AsyncMock]:
        yield mock_conn

    @asynccontextmanager
    async def fake_transaction() -> AsyncIterator[None]:
        yield

    mock_conn.transaction = fake_transaction
    mock_pool = MagicMock()
    mock_pool.acquire = fake_acquire

    mock_manager_repo = AsyncMock()
    manager = MagicMock()
    manager.pseudonym = "Мавлуда"
    mock_manager_repo.get_by_telegram_id.return_value = manager

    svc = ReassignService(mock_pool, mock_manager_repo, ListRowCache())
    with pytest.raises(ReassignWriteError):
        await svc.reassign(contact_id=100, from_manager_id=1, to_manager_id=2)
