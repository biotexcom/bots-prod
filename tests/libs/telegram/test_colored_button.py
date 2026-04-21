"""styled_button -- thin wrapper around InlineKeyboardButton with style field."""

from aiogram.types import InlineKeyboardButton

from libs.telegram.colored_button import styled_button


def test_default_style_is_primary() -> None:
    btn = styled_button("x", "cb")
    assert btn.text == "x"
    assert btn.callback_data == "cb"
    assert isinstance(btn, InlineKeyboardButton)
    assert btn.style == "primary"


def test_success_style() -> None:
    btn = styled_button("ok", "cb2", style="success")
    assert btn.style == "success"


def test_danger_style() -> None:
    btn = styled_button("no", "cb3", style="danger")
    assert btn.style == "danger"
