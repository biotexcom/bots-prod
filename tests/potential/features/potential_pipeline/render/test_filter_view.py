"""Phase S11: filter view render — 5-key keyboard layout + colors + callback_data."""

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


def test_build_filter_keyboard_has_four_rows() -> None:
    """1 solo (today_inbox) + 2 paired + 1 reset/back row = 4."""
    counts = _zero_counts()
    kb = build_filter_keyboard(active=None, counts=counts)
    assert len(kb.inline_keyboard) == 4


def test_solo_today_inbox_row_has_one_button() -> None:
    counts = _zero_counts()
    kb = build_filter_keyboard(active=None, counts=counts)
    assert len(kb.inline_keyboard[0]) == 1


def test_paired_rows_have_two_buttons() -> None:
    counts = _zero_counts()
    kb = build_filter_keyboard(active=None, counts=counts)
    for row in kb.inline_keyboard[1:3]:
        assert len(row) == 2


def test_active_category_button_is_success_style() -> None:
    counts = _zero_counts()
    counts[FilterCategory.PERIOD] = 5
    kb = build_filter_keyboard(active=FilterCategory.PERIOD, counts=counts)
    period_btn = next(
        b for row in kb.inline_keyboard for b in row if "Месячные" in b.text
    )
    assert period_btn.style == "success"


def test_inactive_category_with_count_zero_is_danger_style() -> None:
    counts = _zero_counts()
    kb = build_filter_keyboard(active=None, counts=counts)
    today_btn = next(
        b for row in kb.inline_keyboard for b in row if "На сегодня" in b.text
    )
    assert today_btn.style == "danger"


def test_inactive_category_with_count_nonzero_is_primary_style() -> None:
    counts = _zero_counts()
    counts[FilterCategory.TODAY_INBOX] = 3
    kb = build_filter_keyboard(active=None, counts=counts)
    today_btn = next(
        b for row in kb.inline_keyboard for b in row if "На сегодня" in b.text
    )
    assert today_btn.style == "primary"


def test_reset_button_is_danger_when_no_filter_active() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    reset_btn = next(
        b for row in kb.inline_keyboard for b in row if "Сбросить" in b.text
    )
    assert reset_btn.style == "danger"


def test_reset_button_is_primary_when_filter_active() -> None:
    counts = _zero_counts()
    counts[FilterCategory.TODAY_INBOX] = 1
    kb = build_filter_keyboard(active=FilterCategory.TODAY_INBOX, counts=counts)
    reset_btn = next(
        b for row in kb.inline_keyboard for b in row if "Сбросить" in b.text
    )
    assert reset_btn.style == "primary"


def test_back_button_callback_data_uses_back_to_list_action() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    back_btn = next(b for row in kb.inline_keyboard for b in row if "Назад" in b.text)
    assert back_btn.callback_data is not None
    assert back_btn.callback_data.startswith("flm:")
    assert PotFilterAction.BACK_TO_LIST.value in back_btn.callback_data


def test_category_buttons_use_pot_filter_pick_prefix() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    today_btn = next(
        b for row in kb.inline_keyboard for b in row if "На сегодня" in b.text
    )
    assert today_btn.callback_data is not None
    assert today_btn.callback_data.startswith("flt:")
    assert FilterCategory.TODAY_INBOX.value in today_btn.callback_data


def test_count_displayed_in_label() -> None:
    counts = _zero_counts()
    counts[FilterCategory.TODAY_INBOX] = 7
    kb = build_filter_keyboard(active=None, counts=counts)
    today_btn = next(
        b for row in kb.inline_keyboard for b in row if "На сегодня" in b.text
    )
    assert "(7)" in today_btn.text
