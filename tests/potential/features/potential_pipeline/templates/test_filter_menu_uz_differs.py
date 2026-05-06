"""Phase S18b: bilingual filter-menu templates — UZ ≠ RU snapshots."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)
from potential.models.enums import FilterCategory


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def test_icon_label_returns_icon_for_all_categories() -> None:
    for cat in FilterCategory:
        label = FilterMenuTemplates.icon_label(cat)
        assert label != "?"


def test_btn_reset_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.btn_reset()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.btn_reset()
    assert ru != uz


def test_btn_back_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.btn_back()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.btn_back()
    assert ru != uz


def test_popup_already_active_differs_and_under_limit() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.popup_already_active()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.popup_already_active()
    assert ru != uz
    assert _utf16_len(ru) <= 200
    assert _utf16_len(uz) <= 200


def test_popup_nothing_to_reset_differs_and_under_limit() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.popup_nothing_to_reset()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.popup_nothing_to_reset()
    assert ru != uz
    assert _utf16_len(ru) <= 200
    assert _utf16_len(uz) <= 200


def test_popup_empty_in_category_differs_and_under_limit() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.popup_empty_in_category()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.popup_empty_in_category()
    assert ru != uz
    assert _utf16_len(ru) <= 200
    assert _utf16_len(uz) <= 200


def test_popup_filter_reset_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.popup_filter_reset()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.popup_filter_reset()
    assert ru != uz


def test_popup_pipeline_empty_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.popup_pipeline_empty()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.popup_pipeline_empty()
    assert ru != uz


def test_empty_state_for_all_categories_differs() -> None:
    for cat in FilterCategory:
        _lang_var.set("ru")
        ru = FilterMenuTemplates.empty_state_for(cat)
        _lang_var.set("uz")
        uz = FilterMenuTemplates.empty_state_for(cat)
        assert ru != uz, f"empty_state_for({cat.name}) is same for RU and UZ"
