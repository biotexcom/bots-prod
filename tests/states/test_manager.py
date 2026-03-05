"""Tests for ManagerSG states group."""

from aiogram.fsm.state import StatesGroup

from call_bot.features.trainee.states import ManagerSG


class TestManagerSG:
    def test_is_states_group(self) -> None:
        assert issubclass(ManagerSG, StatesGroup)

    def test_has_batch_list_state(self) -> None:
        assert hasattr(ManagerSG, "batch_list")

    def test_has_contact_card_state(self) -> None:
        assert hasattr(ManagerSG, "contact_card")

    def test_has_onboarding_state(self) -> None:
        assert hasattr(ManagerSG, "onboarding")

    def test_has_exactly_three_states(self) -> None:
        states = ManagerSG.__all_states__
        assert len(states) == 3
