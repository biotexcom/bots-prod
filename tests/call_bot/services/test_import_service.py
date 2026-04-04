"""Tests for ImportService — Phase 11 rework."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import ImportValidationError
from call_bot.models.import_result import ImportResult
from call_bot.services.import_service import (
    ImportService,
    _decode,
    _parse_csv,
    _sanitize,
    _validate_rows,
)


class TestSanitize:
    def test_strips_leading_equals(self) -> None:
        assert _sanitize("=SUM(A1)") == "SUM(A1)"

    def test_strips_leading_plus(self) -> None:
        assert _sanitize("+cmd") == "cmd"

    def test_strips_leading_minus(self) -> None:
        assert _sanitize("-cmd") == "cmd"

    def test_strips_leading_at(self) -> None:
        assert _sanitize("@cmd") == "cmd"

    def test_strips_multiple_formula_chars(self) -> None:
        assert _sanitize("=+@dangerous") == "dangerous"

    def test_safe_string_unchanged(self) -> None:
        assert _sanitize("hello world") == "hello world"

    def test_empty_string(self) -> None:
        assert _sanitize("") == ""

    def test_strips_whitespace(self) -> None:
        assert _sanitize("  hello  ") == "hello"


class TestDecode:
    def test_utf8(self) -> None:
        result = _decode(b"phone\n+998901111111")
        assert "phone" in result

    def test_utf8_bom(self) -> None:
        result = _decode("phone\n+998901111111".encode("utf-8-sig"))
        assert result.startswith("phone")

    def test_windows_1251_fallback(self) -> None:
        # Cyrillic text that is invalid UTF-8 but valid Windows-1251
        text = "phone,name\n+998901111111,Анна"
        raw = text.encode("windows-1251")
        result = _decode(raw)
        assert "phone" in result

    def test_empty_bytes(self) -> None:
        with pytest.raises(ImportValidationError, match="Пустой файл"):
            _decode(b"")

    def test_whitespace_only(self) -> None:
        with pytest.raises(ImportValidationError, match="Пустой файл"):
            _decode(b"   \n  ")


class TestParseCsv:
    def test_comma_delimiter(self) -> None:
        headers, rows = _parse_csv("phone,name\n+998901111111,Anna")
        assert headers == ["phone", "name"]
        assert rows == [["+998901111111", "Anna"]]

    def test_semicolon_delimiter(self) -> None:
        headers, rows = _parse_csv("phone;name\n+998901111111;Anna")
        assert headers == ["phone", "name"]
        assert rows == [["+998901111111", "Anna"]]

    def test_header_normalization(self) -> None:
        headers, _ = _parse_csv("  Phone , NAME \n+998901111111,Anna")
        assert headers == ["phone", "name"]

    def test_duplicate_headers(self) -> None:
        with pytest.raises(ImportValidationError, match=r"[Дд]убл"):
            _parse_csv("phone,phone\n1,2")

    def test_missing_phone_column(self) -> None:
        with pytest.raises(ImportValidationError, match="phone"):
            _parse_csv("name,city\nAnna,Ташкент")

    def test_unknown_column(self) -> None:
        with pytest.raises(ImportValidationError, match=r"[Нн]еизвестн"):
            _parse_csv("phone,unknown_col\n+998901111111,x")

    def test_no_data_rows(self) -> None:
        with pytest.raises(ImportValidationError, match=r"[Нн]ет строк"):
            _parse_csv("phone,name")

    def test_broken_csv(self) -> None:
        with pytest.raises(ImportValidationError):
            _parse_csv("just some random text without any structure")


class TestValidateRows:
    def test_valid_minimal(self) -> None:
        headers = ["phone"]
        rows = [["+998901234567"]]
        result = _validate_rows(headers, rows)
        assert len(result) == 1
        assert result[0]["phone"] == "+998901234567"

    def test_valid_full(self) -> None:
        headers = [
            "phone",
            "name",
            "city",
            "age",
            "height",
            "weight",
            "children_count",
            "cesarean_count",
            "blood_type",
        ]
        rows = [
            [
                "+998901234567",
                "Anna",
                "Ташкент",
                "25",
                "170",
                "60",
                "2",
                "1",
                "I+",
            ]
        ]
        result = _validate_rows(headers, rows)
        assert result[0]["name"] == "Anna"
        assert result[0]["age"] == 25
        assert result[0]["city"] == "Ташкент"

    def test_wrong_column_count(self) -> None:
        with pytest.raises(ImportValidationError, match="Строка 2"):
            _validate_rows(["phone", "name"], [["+998901234567"]])

    def test_empty_phone(self) -> None:
        with pytest.raises(ImportValidationError, match="phone пуст"):
            _validate_rows(["phone"], [[""]])

    def test_invalid_phone(self) -> None:
        with pytest.raises(ImportValidationError, match="phone"):
            _validate_rows(["phone"], [["not-a-phone"]])

    def test_duplicate_phone_in_file(self) -> None:
        with pytest.raises(ImportValidationError, match="дубл"):
            _validate_rows(["phone"], [["+998901234567"], ["+998901234567"]])

    def test_int_field_not_number(self) -> None:
        with pytest.raises(ImportValidationError, match="age"):
            _validate_rows(["phone", "age"], [["+998901234567", "abc"]])

    def test_int_field_fractional(self) -> None:
        with pytest.raises(ImportValidationError, match="age"):
            _validate_rows(["phone", "age"], [["+998901234567", "25.5"]])

    def test_int_field_out_of_range(self) -> None:
        with pytest.raises(ImportValidationError, match=r"age.*0\u2013100"):
            _validate_rows(["phone", "age"], [["+998901234567", "150"]])

    def test_invalid_blood_type(self) -> None:
        with pytest.raises(ImportValidationError, match="blood_type"):
            _validate_rows(
                ["phone", "blood_type"],
                [["+998901234567", "V+"]],
            )

    def test_invalid_city(self) -> None:
        with pytest.raises(ImportValidationError, match="city"):
            _validate_rows(
                ["phone", "city"],
                [["+998901234567", "Москва"]],
            )

    def test_invalid_cesarean_count(self) -> None:
        with pytest.raises(ImportValidationError, match="cesarean_count"):
            _validate_rows(
                ["phone", "cesarean_count"],
                [["+998901234567", "6"]],
            )

    def test_name_too_long(self) -> None:
        with pytest.raises(ImportValidationError, match=r"name.*100"):
            _validate_rows(
                ["phone", "name"],
                [["+998901234567", "A" * 101]],
            )

    def test_sanitizes_formula_injection(self) -> None:
        result = _validate_rows(
            ["phone", "name"],
            [["+998901234567", "=SUM(A1)"]],
        )
        name = result[0]["name"]
        assert isinstance(name, str)
        assert not name.startswith("=")

    def test_empty_optional_fields_skipped(self) -> None:
        result = _validate_rows(
            ["phone", "name", "age"],
            [["+998901234567", "", ""]],
        )
        assert "name" not in result[0]
        assert "age" not in result[0]

    def test_phone_normalized_to_e164(self) -> None:
        result = _validate_rows(["phone"], [["901234567"]])
        phone = result[0]["phone"]
        assert isinstance(phone, str)
        assert phone.startswith("+998")

    def test_int_field_negative_sanitized_to_valid(self) -> None:
        # Leading '-' is stripped by _sanitize (formula injection protection)
        # so "-1" becomes "1" which is valid
        result = _validate_rows(["phone", "age"], [["+998901234567", "-1"]])
        assert result[0]["age"] == 1

    def test_int_field_boundary_zero(self) -> None:
        result = _validate_rows(["phone", "age"], [["+998901234567", "0"]])
        assert result[0]["age"] == 0

    def test_int_field_boundary_max(self) -> None:
        result = _validate_rows(["phone", "age"], [["+998901234567", "100"]])
        assert result[0]["age"] == 100

    def test_valid_blood_type(self) -> None:
        result = _validate_rows(
            ["phone", "blood_type"],
            [["+998901234567", "III+"]],
        )
        assert result[0]["blood_type"] == "III+"

    def test_valid_cesarean_count(self) -> None:
        result = _validate_rows(
            ["phone", "cesarean_count"],
            [["+998901234567", "3"]],
        )
        assert result[0]["cesarean_count"] == 3

    def test_name_normalized_to_title_case(self) -> None:
        """Name is auto-Title-Cased during import."""
        csv = "phone,name\n+998901234567,МУХАББАТХОН АБДУРАХМАНОВА"
        headers, rows = _parse_csv(csv)
        result = _validate_rows(headers, rows)
        assert result[0]["name"] == "Мухаббатхон Абдурахманова"

    def test_multiple_rows_valid(self) -> None:
        result = _validate_rows(
            ["phone", "name"],
            [["+998901234567", "Anna"], ["+998901234568", "Maria"]],
        )
        assert len(result) == 2


def _csv_bytes(lines: list[str], encoding: str = "utf-8") -> bytes:
    return "\n".join(lines).encode(encoding)


def _make_service() -> tuple[ImportService, AsyncMock, AsyncMock, AsyncMock]:
    """Create ImportService with mocked deps.

    Returns (service, phone_checker, writer, phone_writer).
    """
    phone_checker = AsyncMock()
    writer = AsyncMock()
    phone_writer = AsyncMock()
    service = ImportService(
        phone_checker=phone_checker,
        writer=writer,
        phone_writer=phone_writer,
    )
    return service, phone_checker, writer, phone_writer


class TestImportService:
    async def test_full_import(self) -> None:
        service, phone_checker, writer, phone_writer = _make_service()
        phone_checker.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = [1, 2]

        content = _csv_bytes(
            ["phone,name", "+998901234567,Anna", "+998901234568,Maria"],
        )
        result = await service.import_csv(content)

        assert isinstance(result, ImportResult)
        assert result.total == 2
        assert result.imported == 2
        assert result.skipped == 0
        phone_writer.bulk_insert_phones.assert_awaited_once()
        phone_rows = phone_writer.bulk_insert_phones.call_args[0][0]
        assert len(phone_rows) == 2
        assert phone_rows[0]["contact_id"] == 1
        assert phone_rows[0]["is_primary"] is True
        assert phone_rows[0]["country_code"] == "UZ"
        assert phone_rows[1]["contact_id"] == 2

    async def test_contact_rows_exclude_phone_field(self) -> None:
        service, phone_checker, writer, _phone_writer = _make_service()
        phone_checker.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = [10]

        content = _csv_bytes(["phone,name", "+998901234567,Anna"])
        await service.import_csv(content)

        contact_rows = writer.bulk_insert.call_args[0][0]
        assert len(contact_rows) == 1
        assert "phone" not in contact_rows[0]
        assert contact_rows[0]["name"] == "Anna"

    async def test_phone_rows_linked_to_contact_ids(self) -> None:
        service, phone_checker, writer, phone_writer = _make_service()
        phone_checker.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = [100, 200, 300]

        content = _csv_bytes(
            ["phone", "+998901234567", "+998901234568", "+998901234569"],
        )
        await service.import_csv(content)

        phone_rows = phone_writer.bulk_insert_phones.call_args[0][0]
        assert [r["contact_id"] for r in phone_rows] == [100, 200, 300]
        assert all(r["is_primary"] is True for r in phone_rows)
        assert all(r["country_code"] == "UZ" for r in phone_rows)

    async def test_skips_db_duplicates(self) -> None:
        service, phone_checker, writer, phone_writer = _make_service()
        phone_checker.get_existing_phones.return_value = {"+998901234567"}
        writer.bulk_insert.return_value = [1]

        content = _csv_bytes(["phone", "+998901234567", "+998901234568"])
        result = await service.import_csv(content)

        assert result.total == 2
        assert result.imported == 1
        assert result.skipped == 1
        phone_writer.bulk_insert_phones.assert_awaited_once()

    async def test_all_duplicates_in_db(self) -> None:
        service, phone_checker, writer, phone_writer = _make_service()
        phone_checker.get_existing_phones.return_value = {"+998901234567"}

        content = _csv_bytes(["phone", "+998901234567"])
        result = await service.import_csv(content)

        assert result.imported == 0
        assert result.skipped == 1
        writer.bulk_insert.assert_not_awaited()
        phone_writer.bulk_insert_phones.assert_not_awaited()

    async def test_windows_1251_encoding(self) -> None:
        service, phone_checker, writer, _phone_writer = _make_service()
        phone_checker.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = [1]

        content = _csv_bytes(
            ["phone,name", "+998901234567,Анна"],
            encoding="windows-1251",
        )
        result = await service.import_csv(content)

        assert result.imported == 1

    async def test_semicolon_delimiter(self) -> None:
        service, phone_checker, writer, _phone_writer = _make_service()
        phone_checker.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = [1]

        content = _csv_bytes(["phone;name", "+998901234567;Anna"])
        result = await service.import_csv(content)

        assert result.imported == 1

    async def test_fail_fast_raises_not_collects(self) -> None:
        service, _phone_checker, writer, phone_writer = _make_service()

        content = _csv_bytes(["phone,age", "+998901234567,abc"])
        with pytest.raises(ImportValidationError, match="age"):
            await service.import_csv(content)

        writer.bulk_insert.assert_not_awaited()
        phone_writer.bulk_insert_phones.assert_not_awaited()
