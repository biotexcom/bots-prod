"""FSM states for the public ad-intake form."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AdIntakeSG(StatesGroup):
    """Linear: name → age → phone → confirm. Edit re-asks one field → confirm.

    `done` is terminal — post-final messages are silently ignored (NO
    ContentRule registered for it).
    """

    waiting_name = State()
    waiting_age = State()
    waiting_phone = State()
    editing_name = State()
    editing_age = State()
    editing_phone = State()
    waiting_confirm = State()
    done = State()
