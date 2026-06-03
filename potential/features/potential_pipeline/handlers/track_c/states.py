"""FSM StatesGroups for Track C flows."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class OtherFlowSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_end_date = State()


class OtherCancelSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_cancel_date = State()


__all__ = ["OtherCancelSG", "OtherFlowSG"]
