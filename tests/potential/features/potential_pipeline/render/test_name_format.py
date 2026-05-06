"""shorten_name + format_list_name (full name, no abbreviation)."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.name_format import (
    format_list_name,
    shorten_name,
)


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Дилнора", "Дилнора"),
        ("Гульнара Каримова", "Гульнара Каримова"),
        ("Камила Исраилова Болатовна", "Камила Исраилова Болатовна"),
        ("Yulduz Ahmedova", "Yulduz Ahmedova"),
        ("Yulduz Ahmedova Karimovna", "Yulduz Ahmedova Karimovna"),
        ("O'tkir", "O'tkir"),
        ("Дилнора-Гульнара", "Дилнора-Гульнара"),
        ("  Дилнора  ", "Дилнора"),
    ],
)
def test_shorten_name_examples(raw: str, expected: str) -> None:
    assert shorten_name(raw) == expected


def test_shorten_name_empty_returns_fallback_ru() -> None:
    assert shorten_name("") == "без имени"
    assert shorten_name("   ") == "без имени"
    assert shorten_name(None) == "без имени"


def test_shorten_name_empty_returns_fallback_uz() -> None:
    _lang_var.set("uz")
    assert shorten_name(None) == "ismsiz"


@given(
    first=st.text(
        alphabet=st.characters(whitelist_categories=("Lu", "Ll")),
        min_size=1,
        max_size=20,
    ),
    rest=st.lists(
        st.text(
            alphabet=st.characters(whitelist_categories=("Lu", "Ll")),
            min_size=1,
            max_size=20,
        ),
        min_size=0,
        max_size=4,
    ),
)
def test_shorten_property_first_word_intact(first: str, rest: list[str]) -> None:
    raw = " ".join([first, *rest])
    out = shorten_name(raw)
    assert out.startswith(first)
    if rest:
        for word in rest:
            assert word in out


def test_format_list_name_delegates_same_as_shorten() -> None:
    assert format_list_name("Test Name") == shorten_name("Test Name")
