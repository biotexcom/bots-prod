"""Inline-tab anchor keyboard for the single-chat tab UX (Phase S5c).

Replaces S5b's `ReplyKeyboardMarkup` with two coloured `InlineKeyboardButton`s
on a dedicated 'anchor' message above the main message. Tap on an inactive
button → coordinator edits anchor + main; tap on the already-active button →
toast popup via `tab_already_active_popup()`.

Bot API ≥ 9.4 (Apr 2026) for `style="success"` / `style="primary"`.
aiogram ≥ 3.25 for the `style` field on InlineKeyboardButton.
"""

from __future__ import annotations

from typing import Final, Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton

from libs.i18n import _t
from libs.telegram.colored_button import styled_button

type ActiveTab = Literal["obzvon", "potential"]

_OBZVON_RU: Final[str] = "📞 Обзвон"
_OBZVON_UZ: Final[str] = "📞 Qo'ng'iroqlar"
_POTENTIAL_RU: Final[str] = "💎 Потенциальные"
_POTENTIAL_UZ: Final[str] = "💎 Potensial"

OBZVON_LABELS: Final[frozenset[str]] = frozenset({_OBZVON_RU, _OBZVON_UZ})
POTENTIAL_LABELS: Final[frozenset[str]] = frozenset(
    {_POTENTIAL_RU, _POTENTIAL_UZ}
)
ALL_TAB_LABELS: Final[frozenset[str]] = OBZVON_LABELS | POTENTIAL_LABELS


class TabSwitch(CallbackData, prefix="tab"):
    """Inline-tab switch callback (S5c). Payload: tab:obzvon or tab:potential.

    Lives here (not in `call_bot/`) because the only producer is `build_tab_row`
    in this same module. Co-locating producer + payload preserves layering:
    `libs/` MUST NOT depend on `call_bot/`.
    """

    to: ActiveTab


def build_tab_row(*, active_tab: ActiveTab) -> list[InlineKeyboardButton]:
    """Two coloured buttons: [📞 Обзвон] [💎 Потенциальные].

    Active tab → style="success" (green); inactive → style="primary" (blue).
    Callback data carries the TARGET tab the user is requesting.
    Labels are bilingual via `_t`.
    """
    obzvon_label = _t(ru=_OBZVON_RU, uz=_OBZVON_UZ)
    potential_label = _t(ru=_POTENTIAL_RU, uz=_POTENTIAL_UZ)
    return [
        styled_button(
            text=obzvon_label,
            callback_data=TabSwitch(to="obzvon").pack(),
            style="success" if active_tab == "obzvon" else "primary",
        ),
        styled_button(
            text=potential_label,
            callback_data=TabSwitch(to="potential").pack(),
            style="success" if active_tab == "potential" else "primary",
        ),
    ]


def tab_already_active_popup() -> str:
    """Bilingual toast text for the already-active tab tap."""
    return _t(ru="Эта вкладка уже активна", uz="Bu tab allaqachon faol")
