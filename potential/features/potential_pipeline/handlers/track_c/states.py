"""FSM StatesGroups for Track C flows."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class OtherFlowSG(StatesGroup):
    """Compound 2-stage flow for [💭 Другое] entry: text + LLM → calendar.

    Phase S12 — single text-input state + final calendar state. Stage 1
    (text + LLM) writes ZERO DB events; only stage 2 (calendar pick)
    commits.
    """

    waiting_input = State()
    waiting_end_date = State()


class OtherCancelSG(StatesGroup):
    """Compound 2-stage flow for [❌ Отменить]: text + LLM → calendar."""

    waiting_input = State()
    waiting_cancel_date = State()


__all__ = ["OtherCancelSG", "OtherFlowSG"]
