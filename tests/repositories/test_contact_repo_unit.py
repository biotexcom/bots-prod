"""Unit tests for ContactRepository.get_existing_phones."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.repositories.contact_repo import ContactRepository


class TestGetExistingPhones:
    @pytest.mark.asyncio
    async def test_returns_matching_phones(self) -> None:
        client = MagicMock()
        repo = ContactRepository(client)
        table = MagicMock()
        client.schema.return_value.table.return_value = table
        table.select.return_value.in_.return_value.execute = AsyncMock(
            return_value=MagicMock(data=[{"phone": "+998901111111"}]),
        )
        result = await repo.get_existing_phones(["+998901111111", "+998902222222"])
        assert result == {"+998901111111"}

    @pytest.mark.asyncio
    async def test_empty_list_returns_empty_set(self) -> None:
        client = MagicMock()
        repo = ContactRepository(client)
        result = await repo.get_existing_phones([])
        assert result == set()
