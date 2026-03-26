"""Callback data for visa_bot topic menu."""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData


class VisaMenuAction(StrEnum):
    """All visa topic menu actions — single source of truth."""

    ADD_GIRL = "add_girl"
    GIRL_LIST = "girl_list"
    CLEAR = "clear"


class VisaTopicMenuCallback(CallbackData, prefix="visa_menu"):
    """Inline button callback for visa topic menu actions."""

    action: str
