"""Tests for contact card window getter."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import ContactNotFoundError
from call_bot.features.manager_dialog.windows.contact_card import (
    contact_card_getter_impl,
)
from call_bot.models.contact import Contact


def _make_contact(**overrides: object) -> Contact:
    now = datetime.now(UTC)
    defaults: dict[str, object] = {
        "id": 42,
        "phone": "+79001234567",
        "name": "Anna",
        "city": "Moscow",
        "age": 28,
        "height": 170,
        "weight": 60,
        "children_count": 1,
        "cesarean_count": "0",
        "blood_type": "II+",
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestContactCardGetter:
    @pytest.mark.asyncio
    async def test_returns_contact_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert result["phone"] == "+79001234567"
        assert result["name"] == "Anna"
        assert result["city"] == "Moscow"
        assert result["age"] == 28
        assert result["contact_id"] == 42
        reader.get_by_id.assert_awaited_once_with(42)

    @pytest.mark.asyncio
    async def test_builds_card_text_with_all_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()

        result: dict[str, Any] = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert "card_text" in result
        assert "+79001234567" in result["card_text"]
        assert "Anna" in result["card_text"]

    @pytest.mark.asyncio
    async def test_builds_card_text_minimal(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )

        result: dict[str, Any] = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert "+79001234567" in result["card_text"]

    @pytest.mark.asyncio
    async def test_propagates_contact_not_found(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=999)

        with pytest.raises(ContactNotFoundError):
            await contact_card_getter_impl(
                contact_id=999,
                reader=reader,
            )

    @pytest.mark.asyncio
    async def test_name_fallback_to_phone_when_none(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(name=None)

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert result["name"] == "+79001234567"
