"""Tests for onboarding window — getter and button."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.features.trainee.dialog.windows.onboarding import onboarding_getter
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


def _make_manager() -> Manager:
    return Manager(
        id=42,
        telegram_id=100,
        name="Test",
        real_name=None,
        role=ManagerRole.TRAINEE,
        is_active=True,
        sip_line="10001",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_dialog_manager(
    *, manager: Manager | None = None
) -> MagicMock:
    dm = MagicMock()
    dm.dialog_data = {}
    dm.middleware_data = {"trainee": manager} if manager else {}
    return dm


class TestOnboardingGetter:
    @pytest.mark.asyncio
    async def test_returns_instruction_text(self) -> None:
        dm = _make_dialog_manager()
        result = await onboarding_getter(dialog_manager=dm)
        assert "instruction" in result
        assert isinstance(result["instruction"], str)
        assert len(result["instruction"]) > 0

    @pytest.mark.asyncio
    async def test_persists_manager_id(self) -> None:
        manager = _make_manager()
        dm = _make_dialog_manager(manager=manager)
        await onboarding_getter(dialog_manager=dm)
        assert dm.dialog_data["manager_id"] == 42

    @pytest.mark.asyncio
    async def test_persists_sip_line(self) -> None:
        manager = _make_manager()
        dm = _make_dialog_manager(manager=manager)
        await onboarding_getter(dialog_manager=dm)
        assert dm.dialog_data["sip_line"] == "10001"

    @pytest.mark.asyncio
    async def test_no_manager_skips_persist(self) -> None:
        dm = _make_dialog_manager()
        await onboarding_getter(dialog_manager=dm)
        assert "manager_id" not in dm.dialog_data

    @pytest.mark.asyncio
    async def test_on_understood_switches_to_batch_list(self) -> None:
        from call_bot.features.trainee.dialog.windows.onboarding import (
            on_understood,
        )
        from call_bot.features.trainee.states import ManagerSG

        dm = AsyncMock()
        callback = MagicMock()
        widget = MagicMock()
        await on_understood(callback, widget, dm)
        dm.switch_to.assert_called_once_with(ManagerSG.batch_list)
