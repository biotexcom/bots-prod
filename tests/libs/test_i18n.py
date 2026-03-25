"""Tests for i18n helpers."""

import pytest

from libs.i18n import _lang_var, _plural_ru, _plural_uz, _t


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
