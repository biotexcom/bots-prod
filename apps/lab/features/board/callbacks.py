"""Board callback data. Short prefix `labc` keeps the 64-byte budget (handlers.md
§15). `act` is a `LabCardAction` (carry-forward from the 8 magic strings → a typed
enum, so a dead/typo'd button fails fast instead of silently never matching).
"""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData


class LabCardAction(StrEnum):
    ARRIVE = "arr"
    NO_SHOW = "nsh"
    ARRIVE_OK = "arr_ok"
    NO_SHOW_OK = "nsh_ok"
    CANCEL = "cxl"
    # TOPIC is GONE (T30): a send's topic exists in every room from the moment
    # its surfaces are ensured, so the 📂 button is always a URL and there is
    # nothing left to press.


class LabCardCb(CallbackData, prefix="labc"):
    act: LabCardAction
    sid: int
