"""Mock server accepts inline buttons carrying icon_custom_emoji_id (AD3).

The mock's reply_markup validator (`validate_callback_data_size`) only checks
callback_data byte length; extra native button fields like icon_custom_emoji_id
(Bot API 9.4) must pass through untouched, so the 📱 badge button is accepted.
"""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID
from tests.mock_server.validators import validate_callback_data_size


def test_custom_emoji_button_passes_validation() -> None:
    btn = InlineKeyboardButton(
        text="📱",
        callback_data="trainee:contact:1",
        icon_custom_emoji_id=TELEGRAM_EMOJI_ID,
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn]])
    error = validate_callback_data_size(kb.model_dump())
    assert error is None
