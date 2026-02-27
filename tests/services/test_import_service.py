"""Tests for ImportService — Phase 11 rework."""

import pytest

from call_bot.errors import ImportValidationError
from call_bot.services.import_service import _decode, _parse_csv


class TestDecode:
    def test_utf8(self) -> None:
        result = _decode("phone\n+998901111111".encode("utf-8"))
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
        with pytest.raises(ImportValidationError, match="[Дд]убл"):
            _parse_csv("phone,phone\n1,2")

    def test_missing_phone_column(self) -> None:
        with pytest.raises(ImportValidationError, match="phone"):
            _parse_csv("name,city\nAnna,Ташкент")

    def test_unknown_column(self) -> None:
        with pytest.raises(ImportValidationError, match="[Нн]еизвестн"):
            _parse_csv("phone,unknown_col\n+998901111111,x")

    def test_no_data_rows(self) -> None:
        with pytest.raises(ImportValidationError, match="[Нн]ет строк"):
            _parse_csv("phone,name")

    def test_broken_csv(self) -> None:
        with pytest.raises(ImportValidationError):
            _parse_csv("just some random text without any structure")
