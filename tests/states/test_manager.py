"""Tests for ManagerSG states group."""

from aiogram.fsm.state import StatesGroup

from call_bot.features.manager.states import ManagerSG


class TestManagerSG:
    def test_is_states_group(self) -> None:
        assert issubclass(ManagerSG, StatesGroup)

    def test_has_batch_list_state(self) -> None:
        assert hasattr(ManagerSG, "batch_list")

    def test_has_contact_card_state(self) -> None:
        assert hasattr(ManagerSG, "contact_card")

    def test_has_call_result_state(self) -> None:
        assert hasattr(ManagerSG, "call_result")

    def test_has_exactly_three_states(self) -> None:
        states = ManagerSG.__all_states__
        assert len(states) == 3
