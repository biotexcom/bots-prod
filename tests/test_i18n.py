"""Tests for i18n helpers."""

from unittest.mock import patch

import pytest

from call_bot.i18n import _plural_ru, _plural_uz, _t


class TestT:
    def test_returns_ru_when_lang_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            assert _t(ru="Привет", uz="Salom") == "Привет"

    def test_returns_uz_when_lang_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            assert _t(ru="Привет", uz="Salom") == "Salom"

    def test_returns_uz_for_unknown_lang(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "en"
            assert _t(ru="Привет", uz="Salom") == "Salom"


class TestPluralRu:
    @pytest.mark.parametrize(
        ("n", "expected"),
        [
            (1, "контакт"),
            (2, "контакта"),
            (5, "контактов"),
            (11, "контактов"),
            (21, "контакт"),
            (22, "контакта"),
            (25, "контактов"),
            (111, "контактов"),
            (121, "контакт"),
        ],
    )
    def test_plural_forms(self, n: int, expected: str) -> None:
        result = _plural_ru(n, one="контакт", few="контакта", many="контактов")
        assert result == expected


class TestPluralUz:
    def test_one(self) -> None:
        assert _plural_uz(1, one="kontakt", other="kontaktlar") == "kontakt"

    def test_other(self) -> None:
        assert _plural_uz(2, one="kontakt", other="kontaktlar") == "kontaktlar"

    def test_zero(self) -> None:
        assert _plural_uz(0, one="kontakt", other="kontaktlar") == "kontaktlar"
