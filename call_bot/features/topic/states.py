"""FSM states for topic flows."""

from aiogram.fsm.state import State, StatesGroup


class TopicSG(StatesGroup):
    """Local FSM states for topic flows."""

    waiting_csv = State()
    waiting_manager_id = State()
    waiting_passport_photo = State()
    waiting_pseudonym = State()
    waiting_email = State()
    waiting_password = State()
    waiting_sip = State()
