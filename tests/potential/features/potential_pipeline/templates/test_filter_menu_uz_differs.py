"""S7: bilingual filter-menu templates — UZ ≠ RU snapshots."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.filter_menu import (
    FilterMenuTemplates,
)


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def test_menu_title_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.menu_title()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.menu_title()
    assert ru != uz


def test_label_today_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_today(count=5)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_today(count=5)
    assert ru != uz


def test_label_overdue_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_overdue(count=2)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_overdue(count=2)
    assert ru != uz


def test_label_waiting_period_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_waiting_period(count=1)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_waiting_period(count=1)
    assert ru != uz


def test_label_coke_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_coke(count=3)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_coke(count=3)
    assert ru != uz


def test_label_analyses_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_analyses(count=4)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_analyses(count=4)
    assert ru != uz


def test_label_other_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_other(count=2)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_other(count=2)
    assert ru != uz


def test_label_new_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_new(count=2)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_new(count=2)
    assert ru != uz


def test_label_idle_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_idle(count=3)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_idle(count=3)
    assert ru != uz


def test_label_rejected_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_rejected(count=1)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_rejected(count=1)
    assert ru != uz


def test_label_not_joined_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.label_not_joined(count=0)
    _lang_var.set("uz")
    uz = FilterMenuTemplates.label_not_joined(count=0)
    assert ru != uz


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


def test_btn_filter_open_differs() -> None:
    _lang_var.set("ru")
    ru = FilterMenuTemplates.btn_filter_open()
    _lang_var.set("uz")
    uz = FilterMenuTemplates.btn_filter_open()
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


def test_header_format() -> None:
    _lang_var.set("ru")
    s = FilterMenuTemplates.header(total=47)
    assert "47" in s
    assert "Потенциальные" in s


def test_header_with_filter_format() -> None:
    _lang_var.set("ru")
    s = FilterMenuTemplates.header_with_filter(
        matched=5, total=47, filter_label="⏳ Ждут месячные",
    )
    assert "5/47" in s
    assert "Ждут месячные" in s


def test_header_with_filter_truncates_long_label() -> None:
    _lang_var.set("ru")
    very_long = "x" * 50
    s = FilterMenuTemplates.header_with_filter(
        matched=1, total=10, filter_label=very_long,
    )
    # Label was truncated to 30 chars total (27 + "...").
    assert "..." in s
    assert "x" * 50 not in s
