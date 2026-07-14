"""Doctor board callback data. Short prefix `drc` keeps the 64-byte budget
(handlers.md §15) — verified unique against every other `prefix=` in the repo."""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData

from apps.doctor.models.enums import ChosenKind


class DoctorCardAction(StrEnum):
    """Doctor board-card button actions."""

    TOPIC = "topic"
    LIST_SHOW = "lshow"
    LIST_HIDE = "lhide"


class DoctorCardCb(CallbackData, prefix="drc"):
    """Callback for a doctor board card, keyed by case id."""

    act: DoctorCardAction
    cid: int  # case_id


class DoctorVerdictAction(StrEnum):
    """The topic card's verdict-kind machine (ф5 §4.7)."""

    CHOOSE = "ch"  # state 1 → state 2 (the confirm row)
    CONFIRM = "cf"  # state 2 → state 3 (persist chosen_kind)
    BACK = "bk"  # state 2 → state 1


class DoctorVerdictCb(CallbackData, prefix="drv"):
    """Verdict-kind tap on a girl's topic card. Worst packed case
    `drv:cf:approved_with_plan:<id>` = 26 + len(id) bytes (measured, not estimated)
    — inside the 64-byte budget (handlers.md §15); `drv` is grep-verified unique."""

    act: DoctorVerdictAction
    kind: ChosenKind
    cid: int  # case_id
