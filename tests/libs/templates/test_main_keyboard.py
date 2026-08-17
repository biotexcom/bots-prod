"""Tests for inline-tab anchor row + already-active popup (Phase S5c)."""

from __future__ import annotations

import pytest
from aiogram.types import InlineKeyboardButton
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.core.i18n import _lang_var
from libs.templates.main_keyboard import (
    ALL_TAB_LABELS,
    OBZVON_LABELS,
    POTENTIAL_LABELS,
    QA_LABELS,
    TabSwitch,
    build_tab_row,
    qa_unavailable_popup,
    tab_already_active_popup,
)


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


# ---------- TabSwitch CallbackData ----------


@pytest.mark.parametrize("target", ["obzvon", "potential", "qa"])
def test_tab_switch_round_trip(target: str) -> None:
    raw = TabSwitch(to=target).pack()
    parsed = TabSwitch.unpack(raw)
    assert parsed.to == target


def test_tab_switch_under_64_bytes() -> None:
    # Telegram callback_data limit is 64 bytes.
    payload = TabSwitch(to="potential").pack()
    assert len(payload.encode("utf-8")) <= 64


# ---------- build_tab_row ----------


def test_build_tab_row_returns_three_buttons() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert len(row) == 3
    assert all(isinstance(b, InlineKeyboardButton) for b in row)


def test_build_tab_row_active_obzvon_styles() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert row[0].style == "success"
    assert row[1].style == "primary"
    assert row[2].style == "primary"


def test_build_tab_row_active_potential_styles() -> None:
    row = build_tab_row(active_tab="potential")
    assert row[0].style == "primary"
    assert row[1].style == "success"
    assert row[2].style == "primary"


def test_build_tab_row_active_qa_styles() -> None:
    row = build_tab_row(active_tab="qa")
    assert row[0].style == "primary"
    assert row[1].style == "primary"
    assert row[2].style == "success"


def test_build_tab_row_callback_data_round_trip() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert row[0].callback_data is not None
    assert row[1].callback_data is not None
    assert row[2].callback_data is not None
    assert TabSwitch.unpack(row[0].callback_data).to == "obzvon"
    assert TabSwitch.unpack(row[1].callback_data).to == "potential"
    assert TabSwitch.unpack(row[2].callback_data).to == "qa"


def test_build_tab_row_labels_match_constants_ru() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert row[0].text == "📞"
    assert row[1].text == "💎"


def test_build_tab_row_labels_match_constants_uz() -> None:
    _lang_var.set("uz")
    row = build_tab_row(active_tab="obzvon")
    assert row[0].text == "📞"
    assert row[1].text == "💎"


def test_build_tab_row_labels_in_label_sets() -> None:
    row = build_tab_row(active_tab="potential")
    assert row[0].text in OBZVON_LABELS
    assert row[1].text in POTENTIAL_LABELS


# ---------- blocked_tabs (S48 Fix 6 / S52 Fix 7) ----------


def test_build_tab_row_blocked_tabs_danger_style() -> None:
    row = build_tab_row(active_tab="potential", blocked_tabs=frozenset({"obzvon"}))
    obzvon_btn = row[0]
    assert obzvon_btn.style == "danger"


def test_build_tab_row_blocked_tabs_other_stays_success() -> None:
    row = build_tab_row(active_tab="potential", blocked_tabs=frozenset({"obzvon"}))
    potential_btn = row[1]
    assert potential_btn.style == "success"


def test_build_tab_row_no_blocked_tabs_no_danger() -> None:
    row = build_tab_row(active_tab="potential")
    obzvon_btn = row[0]
    assert obzvon_btn.style == "primary"


def test_build_tab_row_blocked_tabs_frozenset_multi() -> None:
    row = build_tab_row(
        active_tab="potential", blocked_tabs=frozenset({"obzvon", "qa"})
    )
    obzvon_btn = row[0]
    assert obzvon_btn.style == "danger"
    qa_btn = row[2]
    assert qa_btn.style == "danger"


# ---------- tab_already_active_popup ----------


def test_tab_already_active_popup_ru_default() -> None:
    assert tab_already_active_popup() == "Эта вкладка уже активна"


def test_tab_already_active_popup_uz() -> None:
    _lang_var.set("uz")
    assert tab_already_active_popup() == "Bu tab allaqachon faol"


# ---------- qa_unavailable_popup ----------


def test_qa_unavailable_popup_ru_default() -> None:
    assert qa_unavailable_popup() == "⚠️ Q&A недоступен"


def test_qa_unavailable_popup_uz() -> None:
    _lang_var.set("uz")
    assert qa_unavailable_popup() == "⚠️ Q&A mavjud emas"


# ---------- label-set invariants (preserved from S5b) ----------


def test_label_sets_are_frozen() -> None:
    assert isinstance(OBZVON_LABELS, frozenset)
    assert isinstance(POTENTIAL_LABELS, frozenset)
    assert isinstance(ALL_TAB_LABELS, frozenset)


def test_label_sets_cover_both_languages() -> None:
    assert frozenset({"📞"}) == OBZVON_LABELS
    assert frozenset({"💎"}) == POTENTIAL_LABELS
    assert frozenset({"❓"}) == QA_LABELS
    assert ALL_TAB_LABELS == OBZVON_LABELS | POTENTIAL_LABELS | QA_LABELS


def test_label_sets_disjoint() -> None:
    assert OBZVON_LABELS.isdisjoint(POTENTIAL_LABELS)


def test_active_tab_source_of_truth_drift_lock() -> None:
    """Lock RedisTraineeSession._VALID_ACTIVE_TABS in sync with ActiveTab Literal."""
    from typing import get_args

    from apps.call_bot.repositories.redis_session import _VALID_ACTIVE_TABS
    from libs.templates.main_keyboard import ActiveTab

    # PEP 695 type-alias: unwrap via __value__
    literal_args = frozenset(get_args(ActiveTab.__value__))
    assert literal_args == _VALID_ACTIVE_TABS, (
        "ActiveTab Literal and _VALID_ACTIVE_TABS frozenset have drifted apart"
    )


def test_legacy_helpers_removed() -> None:
    """S5b's reply-keyboard helpers MUST be gone."""
    from libs.templates import main_keyboard as mk

    assert not hasattr(mk, "main_reply_keyboard")
    assert not hasattr(mk, "opposite_tab_label")


# ---------- property-based ----------


@given(active_tab=st.sampled_from(["obzvon", "potential", "qa"]))
@settings(max_examples=50)
def test_build_tab_row_exactly_one_success_rest_primary(
    active_tab: str,
) -> None:
    """For any valid tab, exactly one button is success and rest are primary."""
    _lang_var.set("ru")
    row = build_tab_row(active_tab=active_tab)  # type: ignore[arg-type]
    styles = [b.style for b in row]
    assert styles.count("success") == 1
    assert styles.count("primary") == 2


@given(
    active_tab=st.sampled_from(["obzvon", "potential", "qa"]),
    blocked_tab=st.sampled_from(["obzvon", "potential", "qa"]),
)
@settings(max_examples=50)
def test_build_tab_row_blocked_tabs_is_danger_property(
    active_tab: str,
    blocked_tab: str,
) -> None:
    """blocked_tabs always gets danger style, regardless of active_tab."""
    _lang_var.set("ru")
    row = build_tab_row(active_tab=active_tab, blocked_tabs=frozenset({blocked_tab}))  # type: ignore[arg-type]
    styles = {b.callback_data: b.style for b in row if b.callback_data}
    blocked_key = TabSwitch(to=blocked_tab).pack()
    assert styles[blocked_key] == "danger"


@given(target=st.sampled_from(["obzvon", "potential", "qa"]))
@settings(max_examples=50)
def test_tab_switch_round_trip_property(target: str) -> None:
    raw = TabSwitch(to=target).pack()
    assert TabSwitch.unpack(raw).to == target
    assert len(raw.encode("utf-8")) <= 64


# ---- 1d Task 22: the 💎 tab 💬 badge -------------------------------------------


def test_tab_row_badge_when_unseen() -> None:
    # Owner 2026-08-18: the 💬N badge is retired everywhere — no bot-mediated
    # correspondence exists anymore; a non-zero badge renders NOTHING.
    row = build_tab_row(active_tab="obzvon", potential_badge=3)
    labels = [b.text for b in row]
    assert "💎" in labels
    assert not any("💬" in t for t in labels)


def test_tab_row_no_badge_when_clean() -> None:
    row = build_tab_row(active_tab="obzvon", potential_badge=0)
    labels = [b.text for b in row]
    assert "💎" in labels
    assert not any("💬" in t for t in labels)
