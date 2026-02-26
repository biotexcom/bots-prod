"""Tests for manager dialog assembly."""

from aiogram_dialog import Dialog

from call_bot.dialogs.manager import manager_dialog
from call_bot.states.manager import ManagerSG


class TestManagerDialog:
    def test_is_dialog(self) -> None:
        assert isinstance(manager_dialog, Dialog)

    def test_has_three_windows(self) -> None:
        assert len(manager_dialog.windows) == 3

    def test_windows_have_correct_states(self) -> None:
        states = {w.get_state() for w in manager_dialog.windows.values()}
        expected = {ManagerSG.batch_list, ManagerSG.contact_card, ManagerSG.call_result}
        assert states == expected
