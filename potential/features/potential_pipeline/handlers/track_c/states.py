"""FSM StatesGroups for Track C flows (Phase S6 Phase 3 + 4)."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class OtherFlowSG(StatesGroup):
    """Compound 2-stage flow for [💭 Другое] entry: text + LLM + calendar.

    Stages 1-4 (text-input + LLM confirm + manual fallback + manual confirm)
    are handled by `libs/flows/text_input_llm.py` -- the constructor expects
    these four state names. Stage 5 (`waiting_end_date`) is the calendar
    pick that finalises the cycle (PM-S3 partial-flow safety: stage-1 SAVE
    writes ZERO DB events; only stage-2 calendar pick commits).
    """

    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()
    waiting_end_date = State()


class OtherCancelSG(StatesGroup):
    """TextInputWithLLMFlow for [❌ Отменить] from sub-other (other_cancelled)."""

    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


__all__ = ["OtherCancelSG", "OtherFlowSG"]
