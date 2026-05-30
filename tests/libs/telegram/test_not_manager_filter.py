"""Unit tests for NotManagerFilter."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

from dishka.integrations.aiogram import CONTAINER_NAME

from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.telegram.filters import NotManagerFilter


def _manager() -> Manager:
    return Manager(
        id=1,
        telegram_id=1,
        pseudonym="M",
        role=ManagerRole.TRAINEE,
        is_active=True,
        created_at=datetime(2025, 1, 1),
    )


def _event(*, has_user: bool, user_id: int = 42) -> MagicMock:
    event = MagicMock()
    event.from_user = MagicMock(id=user_id) if has_user else None
    return event


def _container_with(reader: AsyncMock) -> MagicMock:
    request_ctx = AsyncMock()
    request_ctx.get = AsyncMock(return_value=reader)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=request_ctx)
    cm.__aexit__ = AsyncMock(return_value=False)
    container = MagicMock()
    container.return_value = cm
    return container


async def test_unknown_user_passes() -> None:
    reader = AsyncMock()
    reader.get_by_telegram_id.return_value = None
    flt = NotManagerFilter()
    result = await flt(
        _event(has_user=True), **{CONTAINER_NAME: _container_with(reader)}
    )
    assert result is True


async def test_known_manager_blocked() -> None:
    reader = AsyncMock()
    reader.get_by_telegram_id.return_value = _manager()
    flt = NotManagerFilter()
    result = await flt(
        _event(has_user=True), **{CONTAINER_NAME: _container_with(reader)}
    )
    assert result is False


async def test_no_from_user_returns_false() -> None:
    reader = AsyncMock()
    container = _container_with(reader)
    flt = NotManagerFilter()
    result = await flt(_event(has_user=False), **{CONTAINER_NAME: container})
    assert result is False
    container.assert_not_called()  # short-circuits before any DB lookup
    reader.get_by_telegram_id.assert_not_awaited()
