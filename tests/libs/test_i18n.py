"""Tests for i18n helpers."""

import pytest

from libs.core.i18n import (
    _blood_type_display,
    _city_display,
    _lang_var,
    _plural_ru,
    _plural_uz,
    _t,
    detect_lang,
)


class TestDetectLang:
    @pytest.mark.parametrize(
        ("code", "expected"),
        [
            ("uz", "uz"),
            ("uz-UZ", "uz"),
            ("uz-Latn", "uz"),
            ("uzb", "uz"),  # prefix match, not equality
            ("UZ", "ru"),  # case-sensitive: Telegram sends a lowercase subtag
            ("ru", "ru"),
            ("ru-RU", "ru"),
            ("en", "ru"),
            ("", "ru"),
            (None, "ru"),
        ],
    )
    def test_detect_lang(self, code: str | None, expected: str) -> None:
        assert detect_lang(code) == expected


class TestT:
    def test_returns_ru_when_lang_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            assert _t(ru="Privet", uz="Salom") == "Privet"
        finally:
            _lang_var.reset(token)

    def test_returns_uz_when_lang_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert _t(ru="Privet", uz="Salom") == "Salom"
        finally:
            _lang_var.reset(token)

    def test_returns_uz_for_unknown_lang(self) -> None:
        token = _lang_var.set("en")
        try:
            assert _t(ru="Privet", uz="Salom") == "Salom"
        finally:
            _lang_var.reset(token)

    def test_default_is_ru(self) -> None:
        # ContextVar default is "ru" — no set() needed
        assert _t(ru="Privet", uz="Salom") == "Privet"

    def test_returns_ru_when_uz_not_provided(self) -> None:
        assert _t(ru="Привет") == "Привет"

    def test_returns_ru_when_uz_not_provided_and_lang_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert _t(ru="Привет") == "Привет"
        finally:
            _lang_var.reset(token)


class TestPluralRu:
    @pytest.mark.parametrize(
        ("n", "expected"),
        [
            (1, "kontakt"),
            (2, "kontakta"),
            (5, "kontaktov"),
            (11, "kontaktov"),
            (21, "kontakt"),
            (22, "kontakta"),
            (25, "kontaktov"),
            (111, "kontaktov"),
            (121, "kontakt"),
        ],
    )
    def test_plural_forms(self, n: int, expected: str) -> None:
        result = _plural_ru(n, one="kontakt", few="kontakta", many="kontaktov")
        assert result == expected


class TestPluralUz:
    def test_one(self) -> None:
        assert _plural_uz(1, one="kontakt", other="kontaktlar") == "kontakt"

    def test_other(self) -> None:
        assert _plural_uz(2, one="kontakt", other="kontaktlar") == "kontaktlar"

    def test_zero(self) -> None:
        assert _plural_uz(0, one="kontakt", other="kontaktlar") == "kontaktlar"


class TestCityDisplay:
    def test_russian_returns_as_is(self) -> None:
        token = _lang_var.set("ru")
        try:
            assert _city_display("Ташкент") == "Ташкент"
        finally:
            _lang_var.reset(token)

    def test_uzbek_translates(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert _city_display("Ташкент") == "Toshkent"
        finally:
            _lang_var.reset(token)

    def test_none_returns_none(self) -> None:
        assert _city_display(None) is None

    def test_unknown_city_returns_as_is(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert _city_display("НеизвестныйГород") == "НеизвестныйГород"
        finally:
            _lang_var.reset(token)

    def test_all_14_cities_translate_to_uzbek(self) -> None:
        expected: dict[str, str] = {
            "Ташкент": "Toshkent",
            "Андижанская": "Andijon",
            "Бухарская": "Buxoro",
            "Джизакская": "Jizzax",
            "Кашкадарьинская": "Qashqadaryo",
            "Навоийская": "Navoiy",
            "Наманганская": "Namangan",
            "Самаркандская": "Samarqand",
            "Сурхандарьинская": "Surxondaryo",
            "Сырдарьинская": "Sirdaryo",
            "Ташкентская": "Toshkent v.",
            "Ферганская": "Farg'ona",
            "Хорезмская": "Xorazm",
            "Каракалпакстан": "Qoraqalpog'iston",
        }
        token = _lang_var.set("uz")
        try:
            for ru, uz in expected.items():
                assert _city_display(ru) == uz, f"Expected {ru!r} → {uz!r}"
        finally:
            _lang_var.reset(token)


class TestBloodTypeDisplay:
    def test_russian_returns_as_is(self) -> None:
        token = _lang_var.set("ru")
        try:
            assert _blood_type_display("Не знаю") == "Не знаю"
            assert _blood_type_display("II+") == "II+"
        finally:
            _lang_var.reset(token)

    def test_uzbek_translates_unknown(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert _blood_type_display("Не знаю") == "Bilmayman"
        finally:
            _lang_var.reset(token)

    def test_uzbek_keeps_standard_values(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert _blood_type_display("I+") == "I+"
            assert _blood_type_display("IV-") == "IV-"
        finally:
            _lang_var.reset(token)

    def test_none_returns_none(self) -> None:
        assert _blood_type_display(None) is None
