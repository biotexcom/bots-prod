"""Obzvon-lock render: all buttons danger when locked, icons unchanged (Task 7)."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.call_bot.features.trainee.render_batch import build_batch_content
from apps.call_bot.models.call_state import ContactState
from libs.templates.channel_icons import TELEGRAM_ICON


def _btns(kb: InlineKeyboardMarkup) -> list[InlineKeyboardButton]:
    return [b for row in kb.inline_keyboard for b in row]


def test_locked_forces_all_buttons_danger_keeps_icons() -> None:
    _text, kb = build_batch_content(
        [11],
        {11: ContactState()},
        webapp_url="http://x",
        fresh_ad_ids=frozenset({11}),
        locked=True,
    )
    # contacts + add_contact + next_batch are all red while locked
    assert all(b.style == "danger" for b in _btns(kb))
    fresh = next(b for b in _btns(kb) if b.text == TELEGRAM_ICON)
    assert fresh.style == "danger"  # badge stays, colour forced red under lock


def test_unlocked_keeps_f1_status_colour() -> None:
    _text, kb = build_batch_content([11], {11: ContactState()}, locked=False)
    contact = next(
        b for b in _btns(kb) if b.callback_data and "contact" in b.callback_data
    )
    assert contact.style == "primary"  # F1 status colour (unprocessed → blue)


def test_empty_state_button_danger_when_locked() -> None:
    _text, kb = build_batch_content([], {}, locked=True)
    assert all(b.style == "danger" for b in _btns(kb))
