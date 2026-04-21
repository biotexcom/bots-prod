"""popup_if -- one-liner guard for disabled-button handlers."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aiogram.utils.callback_answer import CallbackAnswer


def popup_if(
    callback_answer: "CallbackAnswer",
    *,
    condition: bool,
    text: str,
) -> bool:
    """Return True when popup was shown -- handler should return immediately.

    Used in connection with @flags.callback_answer(pre=False) -- see
    architecture §3.11.
    """
    if condition:
        callback_answer.text = text
        return True
    return False
