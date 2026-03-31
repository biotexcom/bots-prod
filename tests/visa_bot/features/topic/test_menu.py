"""Tests for visa menu keyboard."""

from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.menu import MENU_ITEMS, build_menu_keyboard


class TestMenuKeyboard:
    def test_menu_items_count(self) -> None:
        assert len(MENU_ITEMS) == 3

    def test_menu_item_actions(self) -> None:
        actions = [item.action for item in MENU_ITEMS]
        expected = [
            VisaMenuAction.ADD_GIRL,
            VisaMenuAction.GIRL_LIST,
            VisaMenuAction.CLEAR,
        ]
        assert actions == expected

    def test_keyboard_has_3_rows(self) -> None:
        keyboard = build_menu_keyboard()
        assert len(keyboard.inline_keyboard) == 3

    def test_one_button_per_row(self) -> None:
        keyboard = build_menu_keyboard()
        for row in keyboard.inline_keyboard:
            assert len(row) == 1

    def test_callback_data_matches(self) -> None:
        keyboard = build_menu_keyboard()
        for row, item in zip(keyboard.inline_keyboard, MENU_ITEMS, strict=True):
            expected = VisaTopicMenuCallback(action=item.action).pack()
            assert row[0].callback_data == expected

    def test_button_labels(self) -> None:
        keyboard = build_menu_keyboard()
        labels = [row[0].text for row in keyboard.inline_keyboard]
        assert "➕" in labels[0]
        assert "📋" in labels[1]
        assert "🧹" in labels[2]
