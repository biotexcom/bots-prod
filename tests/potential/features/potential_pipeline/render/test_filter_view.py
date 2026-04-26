"""S7: filter view render — keyboard layout + colors + callback_data."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.filter_view import (
    build_filter_keyboard,
    build_filter_text,
)
from potential.models.enums import FilterCategory, PotFilterAction


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _zero_counts() -> dict[FilterCategory, int]:
    return dict.fromkeys(FilterCategory, 0)


def test_build_filter_text_returns_menu_title() -> None:
    text = build_filter_text()
    assert "Фильтр" in text


def test_build_filter_keyboard_has_six_rows() -> None:
    """5 category rows of 2 + 1 reset/back row."""
    counts = _zero_counts()
    kb = build_filter_keyboard(active=None, counts=counts)
    assert len(kb.inline_keyboard) == 6


def test_build_filter_keyboard_each_category_row_has_two_buttons() -> None:
    counts = _zero_counts()
    kb = build_filter_keyboard(active=None, counts=counts)
    for row in kb.inline_keyboard[:5]:
        assert len(row) == 2


def test_active_category_button_is_success_style() -> None:
    counts = _zero_counts()
    counts[FilterCategory.WAITING_PERIOD] = 5
    kb = build_filter_keyboard(active=FilterCategory.WAITING_PERIOD, counts=counts)
    waiting_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Ждут месячные" in b.text
    )
    assert waiting_btn.style == "success"


def test_inactive_category_with_count_zero_is_danger_style() -> None:
    counts = _zero_counts()
    kb = build_filter_keyboard(active=None, counts=counts)
    today_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Сегодня" in b.text
    )
    assert today_btn.style == "danger"


def test_inactive_category_with_count_nonzero_is_primary_style() -> None:
    counts = _zero_counts()
    counts[FilterCategory.TODAY] = 3
    kb = build_filter_keyboard(active=None, counts=counts)
    today_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Сегодня" in b.text
    )
    assert today_btn.style == "primary"


def test_reset_button_is_danger_when_no_filter_active() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    reset_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Сбросить" in b.text
    )
    assert reset_btn.style == "danger"


def test_reset_button_is_primary_when_filter_active() -> None:
    counts = _zero_counts()
    counts[FilterCategory.NEW] = 1
    kb = build_filter_keyboard(active=FilterCategory.NEW, counts=counts)
    reset_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Сбросить" in b.text
    )
    assert reset_btn.style == "primary"


def test_back_button_callback_data_uses_back_to_list_action() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    back_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Назад" in b.text
    )
    assert back_btn.callback_data is not None
    assert back_btn.callback_data.startswith("flm:")
    assert PotFilterAction.BACK_TO_LIST.value in back_btn.callback_data


def test_category_buttons_use_pot_filter_pick_prefix() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    today_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Сегодня" in b.text
    )
    assert today_btn.callback_data is not None
    assert today_btn.callback_data.startswith("flt:")
    assert FilterCategory.TODAY.value in today_btn.callback_data


def test_count_displayed_in_label() -> None:
    counts = _zero_counts()
    counts[FilterCategory.NEW] = 7
    kb = build_filter_keyboard(active=None, counts=counts)
    new_btn = next(
        b for row in kb.inline_keyboard for b in row
        if "Новые" in b.text
    )
    assert "(7)" in new_btn.text
