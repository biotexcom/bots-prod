"""5 narrow CallbackData classes per architecture §3.6."""

from __future__ import annotations

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData

from potential.models.enums import FilterCategory

__all__ = [
    "CardAction",
    "FilterCategory",
    "FlowStep",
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
