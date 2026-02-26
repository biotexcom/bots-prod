"""Tests for role-based access filters."""

from unittest.mock import MagicMock, patch

import pytest
from aiogram.types import Message, User

from call_bot.filters.roles import AdminFilter

ADMIN_ID = 111
NON_ADMIN_ID = 999


def _make_message(user_id: int) -> Message:
    """Create a minimal Message mock with given user_id."""
    msg = MagicMock(spec=Message)
    msg.from_user = MagicMock(spec=User)
    msg.from_user.id = user_id
    return msg


def _make_message_no_user() -> Message:
    """Create a Message mock with no from_user."""
    msg = MagicMock(spec=Message)
    msg.from_user = None
    return msg


@pytest.fixture(autouse=True)
def _mock_settings() -> object:
    """Patch get_settings to return controlled admin_ids."""
    settings = MagicMock()
    settings.admin_ids = [ADMIN_ID]
    with patch("call_bot.filters.roles.get_settings", return_value=settings):
        yield


class TestAdminFilter:
    @pytest.mark.asyncio
    async def test_allows_admin(self) -> None:
        f = AdminFilter()
        msg = _make_message(ADMIN_ID)
        assert await f(msg) is True

    @pytest.mark.asyncio
    async def test_rejects_non_admin(self) -> None:
        f = AdminFilter()
        msg = _make_message(NON_ADMIN_ID)
        assert await f(msg) is False

    @pytest.mark.asyncio
    async def test_rejects_no_user(self) -> None:
        f = AdminFilter()
        msg = _make_message_no_user()
        assert await f(msg) is False
