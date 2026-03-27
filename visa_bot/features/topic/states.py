"""FSM states for visa_bot topic handlers."""

from aiogram.fsm.state import State, StatesGroup


class VisaTopicSG(StatesGroup):
    """Visa topic FSM states."""

    waiting_passport_photo = State()
