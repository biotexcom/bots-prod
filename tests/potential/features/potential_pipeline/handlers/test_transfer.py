"""Tests for transfer flow handlers."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from libs.models.enums import ManagerRole
from potential.features.potential_pipeline.handlers.transfer_flow import (
    show_transfer_screen,
)


def _make_manager(tid: int, name: str) -> MagicMock:
    m = MagicMock()
    m.telegram_id = tid
    m.pseudonym = name
    return m


@pytest.mark.asyncio
async def test_transfer_screen_shows_managers() -> None:
    cb = AsyncMock()
    cb.from_user = MagicMock(id=1)
    cb.bot = AsyncMock()
    cb.message = MagicMock(message_id=100)

    card = MagicMock()
    manager_repo = AsyncMock()
    manager_repo.get_active_by_role.return_value = [
        _make_manager(1, "Текущий"),
        _make_manager(2, "Мавлуда"),
        _make_manager(3, "Ислом"),
    ]

    with (
        patch(
            "potential.features.potential_pipeline.handlers.transfer_flow.edit_message",
            new_callable=AsyncMock,
        ),
        patch(
            "potential.features.potential_pipeline.handlers.transfer_flow.build_main_card_text",
            return_value="card text",
        ),
    ):
        await show_transfer_screen(cb, card, manager_repo, tid=1)
    manager_repo.get_active_by_role.assert_awaited_once_with(ManagerRole.TRAINEE)


@pytest.mark.asyncio
async def test_transfer_screen_no_managers_popup() -> None:
    cb = AsyncMock()
    cb.from_user = MagicMock(id=1)
    cb.bot = AsyncMock()
    cb.message = MagicMock(message_id=100)

    card = MagicMock()
    manager_repo = AsyncMock()
    manager_repo.get_active_by_role.return_value = [
        _make_manager(1, "Текущий"),
    ]

    await show_transfer_screen(cb, card, manager_repo, tid=1)
    cb.answer.assert_awaited_once()
