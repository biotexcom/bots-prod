"""Unit tests for ContactRepository."""

from unittest.mock import AsyncMock, MagicMock

from call_bot.repositories.contact_repo import ContactRepository


def _mock_table(client: MagicMock) -> MagicMock:
    """Create a chainable mock table from client.schema(...).table(...)."""
    table = MagicMock()
    client.schema.return_value.table.return_value = table
    # Make all chainable methods return the table itself
    for method in ("select", "eq", "gt", "order", "limit", "range", "in_"):
        getattr(table, method).return_value = table
    table.execute = AsyncMock()
    return table


class TestGetExistingPhones:
    async def test_returns_matching_phones(self) -> None:
        client = MagicMock()
        repo = ContactRepository(client)
        table = _mock_table(client)
        table.execute.return_value = MagicMock(data=[{"phone": "+998901111111"}])
        result = await repo.get_existing_phones(["+998901111111", "+998902222222"])
        assert result == {"+998901111111"}

    async def test_empty_list_returns_empty_set(self) -> None:
        client = MagicMock()
        repo = ContactRepository(client)
        result = await repo.get_existing_phones([])
        assert result == set()


class TestAssignBatch:
    async def test_returns_contacts(self) -> None:
        client = MagicMock()
        # assign_batch uses client.schema(DB_SCHEMA).rpc(...).execute()
        rpc_chain = MagicMock()
        rpc_chain.execute = AsyncMock(
            return_value=MagicMock(
                data=[
                    {
                        "id": 11,
                        "phone": "+79001111111",
                        "created_at": "2026-01-01T00:00:00+00:00",
                        "updated_at": "2026-01-01T00:00:00+00:00",
                    },
                ]
            )
        )
        client.schema.return_value.rpc.return_value = rpc_chain
        repo = ContactRepository(client)

        result = await repo.assign_batch(telegram_id=777, count=5, after_id=10)

        assert len(result) == 1
        assert result[0].id == 11
        client.schema.return_value.rpc.assert_called_once_with(
            "assign_batch",
            {"p_telegram_id": 777, "p_count": 5, "p_after_id": 10},
        )

    async def test_returns_empty_list_when_no_contacts(self) -> None:
        client = MagicMock()
        rpc_chain = MagicMock()
        rpc_chain.execute = AsyncMock(return_value=MagicMock(data=[]))
        client.schema.return_value.rpc.return_value = rpc_chain
        repo = ContactRepository(client)

        result = await repo.assign_batch(telegram_id=777, count=5, after_id=99999)

        assert result == []


class TestCountAll:
    async def test_returns_count(self) -> None:
        client = MagicMock()
        table = _mock_table(client)
        table.execute.return_value = MagicMock(count=42)
        repo = ContactRepository(client)

        result = await repo.count_all()

        assert result == 42

    async def test_returns_zero_when_empty(self) -> None:
        client = MagicMock()
        table = _mock_table(client)
        table.execute.return_value = MagicMock(count=0)
        repo = ContactRepository(client)

        result = await repo.count_all()

        assert result == 0


class TestGetIdAtOffset:
    async def test_returns_id_at_offset(self) -> None:
        client = MagicMock()
        table = _mock_table(client)
        table.execute.return_value = MagicMock(data=[{"id": 500}])
        repo = ContactRepository(client)

        result = await repo.get_id_at_offset(offset=49)

        assert result == 500

    async def test_returns_zero_when_empty(self) -> None:
        client = MagicMock()
        table = _mock_table(client)
        table.execute.return_value = MagicMock(data=[])
        repo = ContactRepository(client)

        result = await repo.get_id_at_offset(offset=99999)

        assert result == 0
