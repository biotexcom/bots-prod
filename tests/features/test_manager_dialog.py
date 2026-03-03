"""Tests for manager dialog assembly."""

from aiogram_dialog import Dialog

from call_bot.features.manager.dialog import create_dialog
from call_bot.features.manager.states import ManagerSG


class TestManagerDialog:
    def test_is_dialog(self) -> None:
        dialog = create_dialog()
        assert isinstance(dialog, Dialog)

    def test_has_two_windows(self) -> None:
        dialog = create_dialog()
        assert len(dialog.windows) == 2

    def test_windows_have_correct_states(self) -> None:
        dialog = create_dialog()
        states = {w.get_state() for w in dialog.windows.values()}
        expected = {ManagerSG.batch_list, ManagerSG.contact_card}
        assert states == expected

    def test_has_name(self) -> None:
        dialog = create_dialog()
        assert dialog.name == "manager_dialog"
