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


def test_default_sets_style_none() -> None:
    btn = styled_button("X", "cb:x", style="default")
    assert btn.style is None


def test_default_renders_text_and_callback_data() -> None:
    btn = styled_button("Поиск", "srch:open", style="default")
    assert btn.text == "Поиск"
    assert btn.callback_data == "srch:open"
