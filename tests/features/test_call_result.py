"""Tests for call result — writes call_state to FSM batch."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.features.manager.dialog.windows.contact_card import (
    on_not_reached_impl,
    on_reached_impl,
)


def _make_batch() -> list[dict[str, Any]]:
    return [
        {"contact_id": 10, "call_state": None},
        {"contact_id": 11, "call_state": None},
        {"contact_id": 12, "call_state": None},
    ]


class TestOnReached:
    @pytest.mark.asyncio
    async def test_sets_reached_in_fsm_batch(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch, "contact_id": 11}

        await on_reached_impl(contact_id=11, dialog_manager=dialog_manager)

        assert batch[1]["call_state"] == "reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_does_not_affect_other_contacts(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch}

        await on_reached_impl(contact_id=10, dialog_manager=dialog_manager)

        assert batch[0]["call_state"] == "reached"
        assert batch[1]["call_state"] is None
        assert batch[2]["call_state"] is None


class TestOnNotReached:
    @pytest.mark.asyncio
    async def test_sets_not_reached_in_fsm_batch(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch, "contact_id": 12}

        await on_not_reached_impl(contact_id=12, dialog_manager=dialog_manager)

        assert batch[2]["call_state"] == "not_reached"
        dialog_manager.switch_to.assert_awaited_once()
