"""Coloured inline button helper (Bot API 9.4+, aiogram 3.25+).

Assumes `aiogram>=3.25` (pinned in pyproject.toml). Fail fast if the field is
missing rather than silently rendering a colourless button in production.
"""

from __future__ import annotations

from typing import Literal

from aiogram.types import InlineKeyboardButton

type ButtonStyle = Literal["primary", "success", "danger", "default"]


def styled_button(
    text: str,
    callback_data: str | None = None,
    *,
    url: str | None = None,
    style: ButtonStyle = "primary",
) -> InlineKeyboardButton:
    if (callback_data is None) == (url is None):
        raise ValueError("styled_button needs exactly one of callback_data/url")
    return InlineKeyboardButton(
        text=text,
        callback_data=callback_data,
        url=url,
        style=None if style == "default" else style,
    )
