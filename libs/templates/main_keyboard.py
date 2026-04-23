"""Reply-keyboard factory for the single-chat tab UX.

One persistent keyboard with ONE button — the OPPOSITE tab. Redis stores the
language-neutral identifier; the button label is picked at render time via `_t`.
"""

from __future__ import annotations

from typing import Final, Literal

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from libs.i18n import _t

type ActiveTab = Literal["obzvon", "potential"]

_OBZVON_RU: Final[str] = "📞 Обзвон"
_OBZVON_UZ: Final[str] = "📞 Qo'ng'iroqlar"
_POTENTIAL_RU: Final[str] = "💎 Потенциальные"
_POTENTIAL_UZ: Final[str] = "💎 Potensial"

OBZVON_LABELS: Final[frozenset[str]] = frozenset({_OBZVON_RU, _OBZVON_UZ})
POTENTIAL_LABELS: Final[frozenset[str]] = frozenset({_POTENTIAL_RU, _POTENTIAL_UZ})
ALL_TAB_LABELS: Final[frozenset[str]] = OBZVON_LABELS | POTENTIAL_LABELS


def opposite_tab_label(active_tab: ActiveTab) -> str:
    """Label for the OPPOSITE tab (= the action the user can take)."""
    if active_tab == "obzvon":
        return _t(ru=_POTENTIAL_RU, uz=_POTENTIAL_UZ)
    return _t(ru=_OBZVON_RU, uz=_OBZVON_UZ)


def main_reply_keyboard(active_tab: ActiveTab) -> ReplyKeyboardMarkup:
    """Build a one-button persistent reply-keyboard showing the OPPOSITE tab."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=opposite_tab_label(active_tab))]],
        is_persistent=True,
        resize_keyboard=True,
    )
