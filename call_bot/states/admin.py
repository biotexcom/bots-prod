"""Admin FSM states for non-dialog flows."""

from aiogram.fsm.state import State, StatesGroup


class AdminSG(StatesGroup):
    """Admin upload flow: /upload -> waiting for CSV document."""

    waiting_csv = State()
