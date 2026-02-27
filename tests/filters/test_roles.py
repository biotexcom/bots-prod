"""Tests for role-based access filters."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.filters.roles import OwnerFilter
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.protocols import ManagerReader

OWNER_ID = 111
NON_OWNER_ID = 999
UNKNOWN_ID = 888


def _make_manager(
    telegram_id: int, role: ManagerRole, *, is_active: bool = True
) -> Manager:
    return Manager(
        id=1,
        telegram_id=telegram_id,
        name="Test",
        real_name=None,
        role=role,
        is_active=is_active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_reader(manager: Manager | None) -> ManagerReader:
    reader = AsyncMock(spec=ManagerReader)
    reader.get_by_telegram_id.return_value = manager
    return reader


class TestOwnerFilter:
    @pytest.mark.asyncio
    async def test_allows_active_owner(self) -> None:
        manager = _make_manager(OWNER_ID, ManagerRole.OWNER)
        reader = _make_reader(manager)
        f = OwnerFilter(reader)
        assert await f(OWNER_ID) is True

    @pytest.mark.asyncio
    async def test_rejects_manager_role(self) -> None:
        manager = _make_manager(NON_OWNER_ID, ManagerRole.MANAGER)
        reader = _make_reader(manager)
        f = OwnerFilter(reader)
        assert await f(NON_OWNER_ID) is False

    @pytest.mark.asyncio
    async def test_rejects_inactive_owner(self) -> None:
        manager = _make_manager(OWNER_ID, ManagerRole.OWNER, is_active=False)
        reader = _make_reader(manager)
        f = OwnerFilter(reader)
        assert await f(OWNER_ID) is False

    @pytest.mark.asyncio
    async def test_rejects_unknown_user(self) -> None:
        reader = _make_reader(None)
        f = OwnerFilter(reader)
        assert await f(UNKNOWN_ID) is False
