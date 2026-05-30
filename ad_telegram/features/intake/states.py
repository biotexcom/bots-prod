"""FSM states for the public ad-intake form."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AdIntakeSG(StatesGroup):
    """Linear: name → age → phone → confirm. Edit re-asks one field → confirm.

    `done` is terminal — post-final text reaches the silent `on_done_message`
    catch-all. A permissive `text` ContentRule IS registered for `done` (see
    intake/__init__.py): the global content filter blocks any state with no
    rule, so that rule is what lets the catch-all run instead of a block reply.
    """

    waiting_name = State()
    waiting_age = State()
    waiting_phone = State()
    editing_name = State()
    editing_age = State()
    editing_phone = State()
    waiting_confirm = State()
    done = State()
