"""Unit tests for CachedManagerLookup."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.telegram.manager_lookup import CachedManagerLookup


def _make_manager(tg_id: int = 555, *, is_active: bool = True) -> Manager:
    return Manager(
        id=1,
        telegram_id=tg_id,
        pseudonym="M",
        role=ManagerRole.TRAINEE,
        is_active=is_active,
        created_at=datetime(2025, 1, 1),
    )


def _container_with(reader: AsyncMock) -> MagicMock:
    request_ctx = AsyncMock()
    request_ctx.get = AsyncMock(return_value=reader)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=request_ctx)
    cm.__aexit__ = AsyncMock(return_value=False)
    container = MagicMock()
    container.return_value = cm
    return container


async def test_returns_manager_and_caches_hit() -> None:
    reader = AsyncMock()
    reader.get_by_telegram_id.return_value = _make_manager()
    container = _container_with(reader)
    lookup = CachedManagerLookup()

    first = await lookup.get(555, container)
    second = await lookup.get(555, container)

    assert first is not None and first.telegram_id == 555
    assert second is first
    reader.get_by_telegram_id.assert_awaited_once()  # second served from cache


async def test_caches_negative_result() -> None:
    reader = AsyncMock()
    reader.get_by_telegram_id.return_value = None
    container = _container_with(reader)
    lookup = CachedManagerLookup()

    assert await lookup.get(777, container) is None
    assert await lookup.get(777, container) is None
    reader.get_by_telegram_id.assert_awaited_once()  # None cached, no 2nd DB call
