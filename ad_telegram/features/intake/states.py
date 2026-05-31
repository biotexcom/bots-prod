"""FSM states for the public ad-intake form."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AdIntakeSG(StatesGroup):
    """Linear: name → age → phone → confirm. Edit re-asks one field → confirm.

    `done` is terminal — every post-submit message is handled by the global
    ContentFilterMiddleware: its `done` rule blocks ALL content types and
    replies with the post-submit hint (auto-deleted after 3s). No terminal
    handler is registered (see intake/__init__.py done-rule).
    """

    waiting_name = State()
    waiting_age = State()
    waiting_phone = State()
    editing_name = State()
    editing_age = State()
    editing_phone = State()
    waiting_confirm = State()
    done = State()
