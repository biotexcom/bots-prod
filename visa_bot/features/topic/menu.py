"""Menu keyboard builder for visa topic."""

from collections.abc import Callable
from dataclasses import dataclass

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.templates import MenuTemplates


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Single menu button definition."""

    action: VisaMenuAction
    label_fn: Callable[[], str]


MENU_ITEMS: list[MenuItem] = [
    MenuItem(action=VisaMenuAction.ADD_GIRL, label_fn=MenuTemplates.btn_add_girl),
    MenuItem(action=VisaMenuAction.GIRL_LIST, label_fn=MenuTemplates.btn_girl_list),
    MenuItem(action=VisaMenuAction.CLEAR, label_fn=MenuTemplates.btn_clear),
]


def build_menu_keyboard() -> InlineKeyboardMarkup:
    """Build inline keyboard from MENU_ITEMS — one button per row."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=item.label_fn(),
                    callback_data=VisaTopicMenuCallback(action=item.action).pack(),
                ),
            ]
            for item in MENU_ITEMS
        ],
    )
