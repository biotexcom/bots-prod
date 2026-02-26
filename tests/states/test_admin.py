"""Tests for admin FSM states."""

from aiogram.fsm.state import StatesGroup

from call_bot.states.admin import AdminSG


class TestAdminSG:
    def test_is_states_group(self) -> None:
        assert issubclass(AdminSG, StatesGroup)

    def test_has_waiting_csv_state(self) -> None:
        assert hasattr(AdminSG, "waiting_csv")

    def test_exactly_one_state(self) -> None:
        states = AdminSG.__all_states__
        assert len(states) == 1
