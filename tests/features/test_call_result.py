"""Tests for call result window on_click handlers."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import ContactNotFoundError
from call_bot.features.manager_dialog.windows.call_result import (
    on_not_reached_impl,
    on_reached_impl,
)
from call_bot.services.results import CallResult


class TestOnReached:
    @pytest.mark.asyncio
    async def test_records_reached_and_switches_back(self) -> None:
        call_result_service = AsyncMock()
        call_result_service.record.return_value = CallResult(
            contact_id=42, status="called"
        )
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {"contact_id": 42}

        await on_reached_impl(
            contact_id=42,
            call_result_service=call_result_service,
            dialog_manager=dialog_manager,
        )

        call_result_service.record.assert_awaited_once_with(contact_id=42, reached=True)
        dialog_manager.switch_to.assert_awaited_once()


class TestOnNotReached:
    @pytest.mark.asyncio
    async def test_records_not_reached_and_switches_back(self) -> None:
        call_result_service = AsyncMock()
        call_result_service.record.return_value = CallResult(
            contact_id=42, status="not_reached"
        )
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {"contact_id": 42}

        await on_not_reached_impl(
            contact_id=42,
            call_result_service=call_result_service,
            dialog_manager=dialog_manager,
        )

        call_result_service.record.assert_awaited_once_with(
            contact_id=42, reached=False
        )
        dialog_manager.switch_to.assert_awaited_once()


class TestErrorPropagation:
    @pytest.mark.asyncio
    async def test_reached_propagates_contact_not_found(self) -> None:
        call_result_service = AsyncMock()
        call_result_service.record.side_effect = ContactNotFoundError(contact_id=999)
        dialog_manager = AsyncMock()

        with pytest.raises(ContactNotFoundError):
            await on_reached_impl(
                contact_id=999,
                call_result_service=call_result_service,
                dialog_manager=dialog_manager,
            )

        dialog_manager.switch_to.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_not_reached_propagates_contact_not_found(self) -> None:
        call_result_service = AsyncMock()
        call_result_service.record.side_effect = ContactNotFoundError(contact_id=999)
        dialog_manager = AsyncMock()

        with pytest.raises(ContactNotFoundError):
            await on_not_reached_impl(
                contact_id=999,
                call_result_service=call_result_service,
                dialog_manager=dialog_manager,
            )

        dialog_manager.switch_to.assert_not_awaited()
