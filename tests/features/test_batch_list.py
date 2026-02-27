"""Tests for batch list window getter and on_click."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.features.manager_dialog.windows.batch_list import (
    batch_list_getter_impl,
    on_contact_selected,
)
from call_bot.models.contact import Contact


def _make_contact(
    contact_id: int,
    phone: str,
    name: str | None = None,
) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id,
        phone=phone,
        name=name,
        created_at=now,
        updated_at=now,
    )


class TestBatchListGetter:
    @pytest.mark.asyncio
    async def test_returns_contacts_list(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
        ]

        result: dict[str, Any] = await batch_list_getter_impl(
            batch_service=batch_service,
        )

        assert result["count"] == 2
        assert result["is_empty"] is False
        assert len(result["contacts"]) == 2
        assert result["contacts"][0]["id"] == 1
        assert result["contacts"][0]["display"] == "Anna"

    @pytest.mark.asyncio
    async def test_uses_phone_when_name_is_none(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", None),
        ]

        result: dict[str, Any] = await batch_list_getter_impl(
            batch_service=batch_service,
        )

        assert result["contacts"][0]["display"] == "+79001111111"

    @pytest.mark.asyncio
    async def test_uses_phone_when_name_is_empty_string(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", ""),
        ]

        result: dict[str, Any] = await batch_list_getter_impl(
            batch_service=batch_service,
        )

        assert result["contacts"][0]["display"] == "+79001111111"

    @pytest.mark.asyncio
    async def test_single_contact_batch(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        result: dict[str, Any] = await batch_list_getter_impl(
            batch_service=batch_service,
        )

        assert result["count"] == 1
        assert result["is_empty"] is False
        assert len(result["contacts"]) == 1

    @pytest.mark.asyncio
    async def test_returns_empty_on_batch_exhausted(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.side_effect = BatchExhaustedError()

        result = await batch_list_getter_impl(batch_service=batch_service)

        assert result["contacts"] == []
        assert result["count"] == 0
        assert result["is_empty"] is True


class TestOnContactSelected:
    @pytest.mark.asyncio
    async def test_stores_contact_id_and_switches(self) -> None:
        callback = AsyncMock()
        widget = AsyncMock()
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {}

        await on_contact_selected(callback, widget, dialog_manager, "42")

        assert dialog_manager.dialog_data["contact_id"] == 42
        dialog_manager.switch_to.assert_awaited_once()
