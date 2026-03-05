"""Manager dialog states."""

from aiogram.fsm.state import State, StatesGroup


class ManagerSG(StatesGroup):
    """Three-window trainee flow: onboarding -> batch list -> contact card."""

    onboarding = State()
    batch_list = State()
    contact_card = State()
