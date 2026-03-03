"""Topic menu — inline keyboard builder with extensible MENU_ITEMS."""

from collections.abc import Callable
from dataclasses import dataclass

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.templates import TopicTemplates


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Single menu button definition."""

    action: str
    label_fn: Callable[[], str]


MENU_ITEMS: list[MenuItem] = [
    MenuItem(action="upload", label_fn=TopicTemplates.btn_upload),
    MenuItem(action="add_manager", label_fn=TopicTemplates.btn_add_manager),
    MenuItem(action="managers", label_fn=TopicTemplates.btn_managers),
    MenuItem(action="clear", label_fn=TopicTemplates.btn_clear),
]


def build_menu_keyboard() -> InlineKeyboardMarkup:
    """Build inline keyboard from MENU_ITEMS list."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=item.label_fn(),
                    callback_data=TopicMenuCallback(action=item.action).pack(),
                ),
            ]
            for item in MENU_ITEMS
        ],
    )
