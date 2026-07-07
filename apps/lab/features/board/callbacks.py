"""Board callback data. Short prefix `labc` keeps the 64-byte budget (handlers.md
§15). `act` is a `LabCardAction` (carry-forward from the 8 magic strings → a typed
enum, so a dead/typo'd button fails fast instead of silently never matching).
"""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData


class LabCardAction(StrEnum):
    LIST_SHOW = "lshow"
    LIST_HIDE = "lhide"
    ARRIVE = "arr"
    NO_SHOW = "nsh"
    ARRIVE_OK = "arr_ok"
    NO_SHOW_OK = "nsh_ok"
    CANCEL = "cxl"
    TOPIC = "topic"
    # Topic-scope panel toggle — distinct from the board's LIST_SHOW/HIDE so the
    # pinned card's [📋] edits the topic card, not the board card (fix-2 §4.11B).
    TOPIC_LIST_SHOW = "tshow"
    TOPIC_LIST_HIDE = "thide"


class LabCardCb(CallbackData, prefix="labc"):
    act: LabCardAction
    sid: int
