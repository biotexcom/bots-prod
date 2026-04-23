"""Tests for main_reply_keyboard factory (Phase S5b)."""

from __future__ import annotations

import pytest
from aiogram.types import ReplyKeyboardMarkup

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
    assert OBZVON_LABELS == frozenset({"📞 Обзвон", "📞 Qo'ng'iroqlar"})
    assert POTENTIAL_LABELS == frozenset(
        {"💎 Потенциальные", "💎 Potensial"}
    )
    assert ALL_TAB_LABELS == OBZVON_LABELS | POTENTIAL_LABELS


def test_label_sets_disjoint() -> None:
    """Tab-switch handler registration relies on OBZVON ∩ POTENTIAL == ∅."""
    assert OBZVON_LABELS.isdisjoint(POTENTIAL_LABELS)
