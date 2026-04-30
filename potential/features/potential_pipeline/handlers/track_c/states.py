"""FSM StatesGroups for Track C flows (Phase S6 + S12 one-step)."""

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
    """One-step TextInputWithLLMFlow for [❌ Отменить] from sub-other."""

    waiting_input = State()


__all__ = ["OtherCancelSG", "OtherFlowSG"]
