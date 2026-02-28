"""Tests for topic menu keyboard builder."""

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.menu import MENU_ITEMS, build_menu_keyboard


class TestTopicMenuCallback:
    def test_pack_unpack_roundtrip(self) -> None:
        cb = TopicMenuCallback(action="upload")
        packed = cb.pack()
        unpacked = TopicMenuCallback.unpack(packed)
        assert unpacked.action == "upload"

    def test_different_actions_produce_different_data(self) -> None:
        upload = TopicMenuCallback(action="upload").pack()
        clear = TopicMenuCallback(action="clear").pack()
        assert upload != clear


class TestBuildMenuKeyboard:
    def test_returns_inline_keyboard(self) -> None:
        kb = build_menu_keyboard()
        assert kb.inline_keyboard is not None
        assert len(kb.inline_keyboard) == len(MENU_ITEMS)

    def test_each_button_has_callback_data(self) -> None:
        kb = build_menu_keyboard()
        for row in kb.inline_keyboard:
            for button in row:
                assert button.callback_data is not None
                # Should be unparseable by TopicMenuCallback
                parsed = TopicMenuCallback.unpack(button.callback_data)
                assert parsed.action in {item.action for item in MENU_ITEMS}

    def test_button_labels_match_menu_items(self) -> None:
        kb = build_menu_keyboard()
        labels = [row[0].text for row in kb.inline_keyboard]
        expected = [item.label_fn() for item in MENU_ITEMS]
        assert labels == expected

    def test_menu_items_not_empty(self) -> None:
        assert len(MENU_ITEMS) >= 3
