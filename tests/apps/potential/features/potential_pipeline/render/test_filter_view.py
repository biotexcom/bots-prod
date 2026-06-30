"""Phase S18b — 3×2 icon-only filter menu keyboard."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.render.filter_view import (
    build_filter_keyboard,
)
from apps.potential.models.enums import FilterCategory, PotFilterAction
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _zero_counts() -> dict[FilterCategory, int]:
    return dict.fromkeys(FilterCategory, 0)


def test_layout_is_3_rows() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    assert len(kb.inline_keyboard) == 3


def test_row_0_has_3_buttons() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    assert len(kb.inline_keyboard[0]) == 3


def test_row_1_has_3_buttons() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    assert len(kb.inline_keyboard[1]) == 3


def test_row_2_has_2_buttons() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    assert len(kb.inline_keyboard[2]) == 2


def test_icon_buttons_row0() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    texts = [b.text for b in kb.inline_keyboard[0]]
    assert texts == ["🆕", "💊🌙", "🤒🥼🧪"]


def test_icon_buttons_row1() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    texts = [b.text for b in kb.inline_keyboard[1]]
    assert texts == ["🔖", "✈️💉", "💤"]


def test_active_filter_is_green() -> None:
    counts = _zero_counts()
    counts[FilterCategory.TRACK_A] = 5
    kb = build_filter_keyboard(active=FilterCategory.TRACK_A, counts=counts)
    btn = kb.inline_keyboard[0][1]
    assert btn.style == "success"


def test_zero_count_is_red() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    btn = kb.inline_keyboard[0][0]
    assert btn.style == "danger"


def test_nonzero_inactive_is_primary() -> None:
    counts = _zero_counts()
    counts[FilterCategory.NEW] = 3
    kb = build_filter_keyboard(active=None, counts=counts)
    btn = kb.inline_keyboard[0][0]
    assert btn.style == "primary"


def test_reset_button_red_when_no_filter() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    reset_btn = next(
        b for row in kb.inline_keyboard for b in row if "Сбросить" in b.text
    )
    assert reset_btn.style == "danger"


def test_reset_button_primary_when_filter_active() -> None:
    counts = _zero_counts()
    counts[FilterCategory.TRACK_A] = 1
    kb = build_filter_keyboard(active=FilterCategory.TRACK_A, counts=counts)
    reset_btn = next(
        b for row in kb.inline_keyboard for b in row if "Сбросить" in b.text
    )
    assert reset_btn.style == "primary"


def test_back_button_callback_data() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    back_btn = next(b for row in kb.inline_keyboard for b in row if "Назад" in b.text)
    assert back_btn.callback_data is not None
    assert PotFilterAction.BACK_TO_LIST.value in back_btn.callback_data


def test_category_button_uses_flt_prefix() -> None:
    kb = build_filter_keyboard(active=None, counts=_zero_counts())
    btn = kb.inline_keyboard[0][0]
    assert btn.callback_data is not None
    assert btn.callback_data.startswith("flt:")
