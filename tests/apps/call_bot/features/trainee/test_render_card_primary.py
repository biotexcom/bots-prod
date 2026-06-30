"""F3: every contact-card button is painted primary (blue)."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.call_bot.features.trainee.render_card import (
    build_card_keyboard,
    build_disposition_keyboard,
)
from apps.call_bot.models.render_flags import CardFlags


def _all(kb: InlineKeyboardMarkup) -> list[InlineKeyboardButton]:
    return [b for row in kb.inline_keyboard for b in row]


def test_call_and_back_buttons_are_primary() -> None:
    kb = build_card_keyboard(7, CardFlags(show_call=True, show_back=True))
    assert _all(kb), "expected buttons"
    assert all(b.style == "primary" for b in _all(kb))


def test_refresh_button_is_primary() -> None:
    kb = build_card_keyboard(7, CardFlags(is_calling=True))
    assert all(b.style == "primary" for b in _all(kb))


def test_edit_webapp_button_is_primary() -> None:
    kb = build_card_keyboard(
        7, CardFlags(show_edit=True), webapp_url="https://example.test"
    )
    edit = next(b for b in _all(kb) if b.web_app is not None)
    assert edit.style == "primary"


def test_disposition_buttons_are_primary() -> None:
    kb = build_disposition_keyboard(7, "answer")
    assert all(b.style == "primary" for b in _all(kb))
    kb2 = build_disposition_keyboard(7, "not_reached")
    assert all(b.style == "primary" for b in _all(kb2))
