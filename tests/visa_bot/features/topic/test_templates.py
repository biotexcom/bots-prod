"""Tests for visa_bot topic templates and callbacks."""

from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.states import VisaTopicSG
from visa_bot.features.topic.templates import MenuTemplates


class TestMenuTemplates:
    def test_header_returns_string(self) -> None:
        result = MenuTemplates.header()
        assert isinstance(result, str)
        assert "VISA" in result

    def test_btn_add_girl(self) -> None:
        assert "➕" in MenuTemplates.btn_add_girl()

    def test_btn_girl_list(self) -> None:
        assert "📋" in MenuTemplates.btn_girl_list()

    def test_btn_clear(self) -> None:
        assert "🧹" in MenuTemplates.btn_clear()


class TestCallbacks:
    def test_callback_prefix(self) -> None:
        cb = VisaTopicMenuCallback(action=VisaMenuAction.CLEAR)
        assert cb.pack().startswith("visa_menu:")

    def test_callback_unpack(self) -> None:
        cb = VisaTopicMenuCallback(action=VisaMenuAction.ADD_GIRL)
        unpacked = VisaTopicMenuCallback.unpack(cb.pack())
        assert unpacked.action == VisaMenuAction.ADD_GIRL

    def test_enum_has_all_actions(self) -> None:
        assert len(VisaMenuAction) == 3
        assert set(VisaMenuAction) == {"add_girl", "girl_list", "clear"}


class TestStates:
    def test_states_group_exists(self) -> None:
        assert hasattr(VisaTopicSG, "__all_states__")
