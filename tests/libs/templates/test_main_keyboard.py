"""Tests for main_reply_keyboard factory (Phase S5b)."""

from __future__ import annotations

import pytest
from aiogram.types import ReplyKeyboardMarkup
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.i18n import _lang_var
from libs.templates.main_keyboard import (
    ALL_TAB_LABELS,
    OBZVON_LABELS,
    POTENTIAL_LABELS,
    main_reply_keyboard,
    opposite_tab_label,
)


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


def test_obzvon_active_shows_potentialnye_button_ru() -> None:
    kb = main_reply_keyboard("obzvon")
    assert isinstance(kb, ReplyKeyboardMarkup)
    assert kb.is_persistent is True
    assert kb.resize_keyboard is True
    assert len(kb.keyboard) == 1
    assert len(kb.keyboard[0]) == 1
    assert kb.keyboard[0][0].text == "💎 Потенциальные"


def test_potential_active_shows_obzvon_button_ru() -> None:
    kb = main_reply_keyboard("potential")
    assert kb.keyboard[0][0].text == "📞 Обзвон"


def test_uz_branch_obzvon() -> None:
    _lang_var.set("uz")
    kb = main_reply_keyboard("obzvon")
    assert kb.keyboard[0][0].text == "💎 Potensial"


def test_uz_branch_potential() -> None:
    _lang_var.set("uz")
    kb = main_reply_keyboard("potential")
    assert kb.keyboard[0][0].text == "📞 Qo'ng'iroqlar"


@pytest.mark.parametrize("active_tab", ["obzvon", "potential"])
def test_keyboard_has_exactly_one_button(active_tab: str) -> None:
    kb = main_reply_keyboard(active_tab)  # type: ignore[arg-type]
    assert len(kb.keyboard) == 1
    assert len(kb.keyboard[0]) == 1


def test_opposite_label_obzvon_is_potential_ru() -> None:
    assert opposite_tab_label("obzvon") == "💎 Потенциальные"


def test_opposite_label_potential_is_obzvon_ru() -> None:
    assert opposite_tab_label("potential") == "📞 Обзвон"


def test_label_sets_are_frozen() -> None:
    assert isinstance(OBZVON_LABELS, frozenset)
    assert isinstance(POTENTIAL_LABELS, frozenset)
    assert isinstance(ALL_TAB_LABELS, frozenset)


def test_label_sets_cover_both_languages() -> None:
    assert frozenset({"📞 Обзвон", "📞 Qo'ng'iroqlar"}) == OBZVON_LABELS
    assert frozenset(
        {"💎 Потенциальные", "💎 Potensial"}
    ) == POTENTIAL_LABELS
    assert ALL_TAB_LABELS == OBZVON_LABELS | POTENTIAL_LABELS


def test_label_sets_disjoint() -> None:
    """Tab-switch handler registration relies on OBZVON ∩ POTENTIAL == ∅."""
    assert OBZVON_LABELS.isdisjoint(POTENTIAL_LABELS)


def test_active_tab_source_of_truth_drift_lock() -> None:
    """Lock RedisTraineeSession._VALID_ACTIVE_TABS in sync with ActiveTab Literal."""
    from typing import get_args

    from call_bot.repositories.redis_session import _VALID_ACTIVE_TABS
    from libs.templates.main_keyboard import ActiveTab

    # PEP 695 type-alias: unwrap via __value__
    literal_args = frozenset(get_args(ActiveTab.__value__))  # type: ignore[attr-defined]
    assert literal_args == _VALID_ACTIVE_TABS, (
        "ActiveTab Literal and _VALID_ACTIVE_TABS frozenset have drifted apart"
    )


# Hypothesis property-based tests


@given(active_tab=st.sampled_from(["obzvon", "potential"]))
@settings(max_examples=50)
def test_keyboard_one_button_property(active_tab: str) -> None:
    """For any valid tab, the keyboard has exactly one button."""
    _lang_var.set("ru")
    kb = main_reply_keyboard(active_tab)  # type: ignore[arg-type]
    assert len(kb.keyboard) == 1
    assert len(kb.keyboard[0]) == 1


@given(active_tab=st.sampled_from(["obzvon", "potential"]))
@settings(max_examples=50)
def test_opposite_tab_stable_property(active_tab: str) -> None:
    """opposite(opposite(x)) is a stable RU label pair."""
    _lang_var.set("ru")
    label1 = opposite_tab_label(active_tab)  # type: ignore[arg-type]
    other: str = "potential" if active_tab == "obzvon" else "obzvon"
    label2 = opposite_tab_label(other)  # type: ignore[arg-type]
    # opposite of opposite returns to the original direction's label
    assert label1 != label2
    assert {label1, label2} <= ALL_TAB_LABELS
