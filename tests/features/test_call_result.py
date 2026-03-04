"""Tests for call result — writes call_state to FSM batch."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.features.trainee.dialog.windows.contact_card import _record_result


def _make_batch() -> list[dict[str, Any]]:
    return [
        {"contact_id": 10, "call_state": None},
        {"contact_id": 11, "call_state": None},
        {"contact_id": 12, "call_state": None},
    ]


class TestRecordResult:
    @pytest.mark.asyncio
    async def test_sets_reached_in_fsm_batch(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch, "contact_id": 11}

        await _record_result("reached", dialog_manager)

        assert batch[1]["call_state"] == "reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_sets_not_reached_in_fsm_batch(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch, "contact_id": 12}

        await _record_result("not_reached", dialog_manager)

        assert batch[2]["call_state"] == "not_reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_does_not_affect_other_contacts(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch, "contact_id": 10}

        await _record_result("reached", dialog_manager)

        assert batch[0]["call_state"] == "reached"
        assert batch[1]["call_state"] is None
        assert batch[2]["call_state"] is None
