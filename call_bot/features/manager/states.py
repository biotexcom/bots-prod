"""Manager dialog states."""

from aiogram.fsm.state import State, StatesGroup


class ManagerSG(StatesGroup):
    """Two-window manager flow: batch list -> contact card."""

    batch_list = State()
    contact_card = State()
