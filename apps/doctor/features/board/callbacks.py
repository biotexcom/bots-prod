"""Doctor board callback data. Short prefix `drc` keeps the 64-byte budget
(handlers.md §15) — verified unique against every other `prefix=` in the repo."""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData


class DoctorCardAction(StrEnum):
    """Doctor board-card button actions."""

    TOPIC = "topic"
    LIST_SHOW = "lshow"
    LIST_HIDE = "lhide"


class DoctorCardCb(CallbackData, prefix="drc"):
    """Callback for a doctor board card, keyed by case id."""

    act: DoctorCardAction
    cid: int  # case_id
