"""Tests for call result — writes call_state to FSM batch."""

import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext

from call_bot.features.trainee.dialog.windows.contact_card import _record_result


def _make_batch() -> list[dict[str, Any]]:
    return [
        {"contact_id": 10, "call_state": None},
        {"contact_id": 11, "call_state": None},
        {"contact_id": 12, "call_state": None},
    ]


def _mock_dialog_manager(batch: list[dict[str, Any]], contact_id: int) -> AsyncMock:
    """Create AsyncMock dialog_manager with properly mocked FSMContext."""
    dialog_manager = AsyncMock()
    dialog_manager.dialog_data = {"batch": batch, "contact_id": contact_id}
    fsm_context = AsyncMock(spec=FSMContext)
    dialog_manager.middleware_data = MagicMock()
    dialog_manager.middleware_data.__getitem__ = MagicMock(
        side_effect=lambda key: fsm_context if key == "state" else MagicMock(),
    )
    return dialog_manager


class TestRecordResult:
    @pytest.mark.asyncio
    async def test_sets_reached_in_fsm_batch(self) -> None:
        batch = _make_batch()
        dialog_manager = _mock_dialog_manager(batch, contact_id=11)

        await _record_result("reached", dialog_manager)

        assert batch[1]["call_state"] == "reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_sets_not_reached_in_fsm_batch(self) -> None:
        batch = _make_batch()
        dialog_manager = _mock_dialog_manager(batch, contact_id=12)

        await _record_result("not_reached", dialog_manager)

        assert batch[2]["call_state"] == "not_reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_does_not_affect_other_contacts(self) -> None:
        batch = _make_batch()
        dialog_manager = _mock_dialog_manager(batch, contact_id=10)

        await _record_result("reached", dialog_manager)

        assert batch[0]["call_state"] == "reached"
        assert batch[1]["call_state"] is None
        assert batch[2]["call_state"] is None

    @pytest.mark.asyncio
    async def test_clears_call_initiated_at(self) -> None:
        """_record_result must clear call_initiated_at from batch entry."""
        batch: list[dict[str, Any]] = [
            {
                "contact_id": 10,
                "call_state": None,
                "call_initiated_at": time.monotonic() - 90,
            },
        ]
        dialog_manager = _mock_dialog_manager(batch, contact_id=10)

        await _record_result("reached", dialog_manager)

        assert batch[0]["call_state"] == "reached"
        assert "call_initiated_at" not in batch[0]

    @pytest.mark.asyncio
    async def test_clears_call_initiated_at_from_fsm_context(self) -> None:
        """_record_result must clear call_initiated_at from FSM context."""
        batch: list[dict[str, Any]] = [
            {"contact_id": 10, "call_state": None},
        ]
        dialog_manager = _mock_dialog_manager(batch, contact_id=10)

        await _record_result("reached", dialog_manager)

        fsm_context: AsyncMock = dialog_manager.middleware_data["state"]
        fsm_context.update_data.assert_awaited_once_with(call_initiated_at=None)
