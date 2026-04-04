"""Tests for ContactPhoneRepository (mocked Supabase client).

Unit tests — verify correct Supabase calls and response parsing.
Real DB integration is covered by endpoint tests (test_form.py).
"""

from unittest.mock import AsyncMock, MagicMock

from call_bot.models.contact_phone import ContactPhone
from call_bot.repositories.contact_phone_repo import (
    ContactPhoneRepository,
)


def _phone_row(
    phone_id: int = 1,
    contact_id: int = 42,
    phone: str = "+998901234567",
    is_primary: bool = True,
) -> dict:
    return {
        "id": phone_id,
        "contact_id": contact_id,
        "phone": phone,
        "country_code": "UZ",
        "is_primary": is_primary,
        "has_telegram": False,
        "telegram_username": None,
        "has_whatsapp": False,
        "created_at": "2026-01-01T00:00:00+00:00",
    }


def _make_select_client(data: list[dict]) -> MagicMock:
    """Mock client for get_by_contact_id (sync chaining → async execute)."""
    client = MagicMock()
    execute_result = MagicMock(data=data)
    order2 = MagicMock()
    order2.execute = AsyncMock(return_value=execute_result)
    order1 = MagicMock()
    order1.order.return_value = order2
    eq = MagicMock()
    eq.order.return_value = order1
    select = MagicMock()
    select.eq.return_value = eq
    table = MagicMock()
    table.select.return_value = select
    client.schema.return_value.table.return_value = table
    return client


def _make_rpc_client(data: list[dict]) -> MagicMock:
    """Mock client for replace_phones (sync chaining → async execute)."""
    client = MagicMock()
    execute_result = MagicMock(data=data)
    rpc_chain = MagicMock()
    rpc_chain.execute = AsyncMock(return_value=execute_result)
    client.schema.return_value.rpc.return_value = rpc_chain
    return client


class TestGetByContactId:
    async def test_returns_empty_list(self) -> None:
        client = _make_select_client([])
        repo = ContactPhoneRepository(client)

        result = await repo.get_by_contact_id(42)

        assert result == []

    async def test_returns_phones_as_models(self) -> None:
        rows = [
            _phone_row(phone_id=2, is_primary=True, phone="+9989000001"),
            _phone_row(phone_id=1, is_primary=False, phone="+9989000002"),
        ]
        client = _make_select_client(rows)
        repo = ContactPhoneRepository(client)

        result = await repo.get_by_contact_id(42)

        assert len(result) == 2
        assert all(isinstance(p, ContactPhone) for p in result)
        assert result[0].is_primary is True
        assert result[0].phone == "+9989000001"
        assert result[1].is_primary is False


class TestReplacePhones:
    async def test_calls_rpc_and_returns_models(self) -> None:
        rows = [
            _phone_row(phone_id=10, phone="+998900000011"),
            _phone_row(
                phone_id=11, phone="+79001234567", is_primary=False,
            ),
        ]
        client = _make_rpc_client(rows)
        repo = ContactPhoneRepository(client)

        phones_input = [
            {"phone": "+998900000011", "is_primary": True},
            {"phone": "+79001234567", "is_primary": False},
        ]
        result = await repo.replace_phones(42, phones_input)

        assert len(result) == 2
        assert all(isinstance(p, ContactPhone) for p in result)
        client.schema.return_value.rpc.assert_called_once()
        call_args = client.schema.return_value.rpc.call_args
        assert call_args[0][0] == "replace_contact_phones"
        assert call_args[0][1]["p_contact_id"] == 42

    async def test_preserves_telegram_fields(self) -> None:
        rows = [
            {
                **_phone_row(phone_id=20, phone="+998900000021"),
                "has_telegram": True,
                "telegram_username": "testuser",
            },
        ]
        client = _make_rpc_client(rows)
        repo = ContactPhoneRepository(client)

        result = await repo.replace_phones(42, [
            {
                "phone": "+998900000021",
                "is_primary": True,
                "has_telegram": True,
                "telegram_username": "testuser",
            },
        ])
        assert result[0].has_telegram is True
        assert result[0].telegram_username == "testuser"
