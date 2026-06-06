"""Mock server accepts a web_app button carrying a Bot API 9.4 `style` (F3).

The mock's reply_markup validator (`validate_callback_data_size`) only checks
callback_data byte length; extra native button fields — `style` (colored
buttons) alongside `web_app` (Mini App) — must pass through untouched so the
blue ✏️ edit button is accepted just like production sends it.
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from tests.mock_server.validators import validate_callback_data_size


def test_styled_webapp_button_passes_validation() -> None:
    btn = InlineKeyboardButton(
        text="✏️",
        web_app=WebAppInfo(url="https://example.test/?contact_id=1"),
        style="primary",
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn]])
    error = validate_callback_data_size(kb.model_dump())
    assert error is None


def test_styled_callback_button_passes_validation() -> None:
    btn = InlineKeyboardButton(
        text="📞",
        callback_data="trainee:call:1",
        style="primary",
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn]])
    error = validate_callback_data_size(kb.model_dump())
    assert error is None
