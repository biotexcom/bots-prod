"""Board callback data. Short prefix `labc` keeps the 64-byte budget (handlers.md
§15). `act` is one of: lshow / lhide / arr / nsh / arr_ok / nsh_ok / cxl / topic.
"""

from aiogram.filters.callback_data import CallbackData


class LabCardCb(CallbackData, prefix="labc"):
    act: str
    sid: int
