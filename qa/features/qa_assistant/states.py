from aiogram.fsm.state import State, StatesGroup


class QASg(StatesGroup):
    waiting_question = State()
    waiting_response = State()
