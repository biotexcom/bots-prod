"""5 narrow CallbackData classes per architecture §3.6."""

from __future__ import annotations

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData

from potential.models.enums import FilterCategory

__all__ = [
    "CardAction",
    "FilterCategory",
    "FlowStep",
    "PeriodSub",
    "PeriodSubAction",
    "PotCard",
    "PotFilter",
    "PotFlow",
    "PotListOpen",
    "PotListPage",
]


class PotListPage(CallbackData, prefix="lp"):
    page: int


class PotListOpen(CallbackData, prefix="lo"):
    contact_id: int


class PotFilter(CallbackData, prefix="flt"):
    category: FilterCategory


class CardAction(StrEnum):
    PERIOD = "period"
    ANALYSES = "analyses"
    OTHER = "other"
    FINAL = "final"
    HISTORY = "history"
    RETURN_TO_QUEUE = "return_to_queue"
    ARCHIVE = "archive"
    BACK_TO_LIST = "back_to_list"


class PotCard(CallbackData, prefix="c"):
    action: CardAction


class FlowStep(StrEnum):
    SAVE_LLM = "save_llm"
    EDIT_MANUAL = "edit_manual"
    SAVE_MANUAL = "save_manual"
    CANCEL = "cancel"


class PotFlow(CallbackData, prefix="f"):
    step: FlowStep


class PeriodSubAction(StrEnum):
    """Sub-card actions for Track A (Phase S4).

    Values persisted only in callback_data (no DB implication); safe to rename.
    """

    WAITING_BACK = "waiting_back"
    WAITING_RESCHEDULE = "waiting_reschedule"
    WAITING_CANCEL = "waiting_cancel"
    WAITING_START_COKE = "waiting_start_coke"
    COKE_BACK = "coke_back"
    COKE_FINISH = "coke_finish"
    COKE_STOP = "coke_stop"


class PeriodSub(CallbackData, prefix="psub"):
    """Click on a Track A sub-card button. contact_id read from FSM data."""

    action: PeriodSubAction
