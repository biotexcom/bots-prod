from aiogram.fsm.state import State, StatesGroup


class AddContactSG(StatesGroup):
    waiting_phone = State()
