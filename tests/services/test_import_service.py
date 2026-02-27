"""Tests for ImportService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import ImportValidationError
from call_bot.services.import_service import ImportService
from call_bot.services.results import ImportResult


def _csv_bytes(lines: list[str]) -> bytes:
    """Helper to create CSV bytes from lines."""
    return "\n".join(lines).encode("utf-8")


class TestImportCsv:
    @pytest.mark.asyncio
    async def test_import_minimal_csv(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 2
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", "+79001111111", "+79002222222"])
        result = await service.import_csv(csv)

        assert isinstance(result, ImportResult)
        assert result.total == 2
        assert result.imported == 2
        assert result.skipped == 0

    @pytest.mark.asyncio
    async def test_import_with_optional_fields(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(
            [
                "phone,name,city,age",
                "+79001111111,Anna,Moscow,28",
            ]
        )
        result = await service.import_csv(csv)

        assert result.imported == 1
        # Verify the row dict passed to bulk_insert
        call_args = writer.bulk_insert.call_args[0][0]
        assert call_args[0]["name"] == "Anna"
        assert call_args[0]["city"] == "Moscow"
        assert call_args[0]["age"] == 28

    @pytest.mark.asyncio
    async def test_skips_duplicates(self) -> None:
        from datetime import UTC, datetime

        from call_bot.models.contact import Contact

        now = datetime.now(UTC)
        existing = Contact(
            id=1,
            phone="+79001111111",
            created_at=now,
            updated_at=now,
        )
        reader = AsyncMock()
        writer = AsyncMock()
        # First phone exists, second doesn't
        reader.get_by_phone.side_effect = [existing, None]
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", "+79001111111", "+79002222222"])
        result = await service.import_csv(csv)

        assert result.total == 2
        assert result.imported == 1
        assert result.skipped == 1

    @pytest.mark.asyncio
    async def test_skips_csv_duplicates_within_file(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", "+79001111111", "+79001111111"])
        result = await service.import_csv(csv)

        assert result.total == 2
        assert result.imported == 1
        assert result.skipped == 1

    @pytest.mark.asyncio
    async def test_raises_on_missing_phone_column(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["name,city", "Anna,Moscow"])
        with pytest.raises(ImportValidationError, match="phone"):
            await service.import_csv(csv)

    @pytest.mark.asyncio
    async def test_raises_on_empty_csv(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        service = ImportService(reader=reader, writer=writer)

        with pytest.raises(ImportValidationError, match=r"[Ee]mpty"):
            await service.import_csv(b"")

    @pytest.mark.asyncio
    async def test_strips_formula_injection(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone,name", "+79001111111,=SUM(A1)"])
        await service.import_csv(csv)

        call_args = writer.bulk_insert.call_args[0][0]
        assert not call_args[0]["name"].startswith("=")

    @pytest.mark.asyncio
    async def test_normalizes_phone(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", " +7 900 111 11 11 "])
        await service.import_csv(csv)

        call_args = writer.bulk_insert.call_args[0][0]
        assert call_args[0]["phone"] == "+79001111111"
        reader.get_by_phone.assert_awaited_once_with("+79001111111")

    @pytest.mark.asyncio
    async def test_skips_row_with_empty_phone(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone,name", ",Anna", "+79001111111,Maria"])
        result = await service.import_csv(csv)

        assert result.total == 2
        assert result.imported == 1
        assert len(result.errors) == 1

    @pytest.mark.asyncio
    async def test_integer_fields_parsed(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(
            [
                "phone,age,height,weight,children_count",
                "+79001111111,28,170,60,2",
            ]
        )
        await service.import_csv(csv)

        row = writer.bulk_insert.call_args[0][0][0]
        assert row["age"] == 28
        assert row["height"] == 170
        assert row["weight"] == 60
        assert row["children_count"] == 2

    @pytest.mark.asyncio
    async def test_cesarean_count_field_parsed(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(
            [
                "phone,cesarean_count",
                "+79001111111,2",
            ]
        )
        await service.import_csv(csv)

        row = writer.bulk_insert.call_args[0][0][0]
        assert row["cesarean_count"] == "2"

    @pytest.mark.asyncio
    async def test_non_numeric_int_field_skipped(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(
            [
                "phone,age,name",
                "+79001111111,abc,Anna",
            ]
        )
        await service.import_csv(csv)

        row = writer.bulk_insert.call_args[0][0][0]
        assert "age" not in row
        assert row["name"] == "Anna"
