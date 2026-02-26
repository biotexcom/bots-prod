"""Manager dialog states."""

from aiogram.fsm.state import State, StatesGroup


class ManagerSG(StatesGroup):
    """Three-window manager flow: batch list -> contact card -> call result."""

    batch_list = State()
    contact_card = State()
    call_result = State()
