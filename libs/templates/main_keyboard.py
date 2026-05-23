"""Inline-tab anchor keyboard for the single-chat tab UX (Phase S5c).

Replaces S5b's `ReplyKeyboardMarkup` with two coloured `InlineKeyboardButton`s
on a dedicated 'anchor' message above the main message. Tap on an inactive
button → coordinator edits anchor + main; tap on the already-active button →
toast popup via `tab_already_active_popup()`.

Bot API ≥ 9.4 (Apr 2026) for `style="success"` / `style="primary"` / `style="danger"`.
aiogram ≥ 3.25 for the `style` field on InlineKeyboardButton.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton

from libs.i18n import _t
from libs.telegram.colored_button import styled_button

if TYPE_CHECKING:
    from libs.telegram.colored_button import ButtonStyle

type ActiveTab = Literal["obzvon", "potential", "qa"]

_OBZVON_RU: Final[str] = "📞 Обзвон"
_OBZVON_UZ: Final[str] = "📞 Qo'ng'iroqlar"
_POTENTIAL_RU: Final[str] = "💎 Потенциальные"
_POTENTIAL_UZ: Final[str] = "💎 Potensial"

_QA_RU: Final[str] = "❓"
_QA_UZ: Final[str] = "❓"

OBZVON_LABELS: Final[frozenset[str]] = frozenset({_OBZVON_RU, _OBZVON_UZ})
POTENTIAL_LABELS: Final[frozenset[str]] = frozenset({_POTENTIAL_RU, _POTENTIAL_UZ})
QA_LABELS: Final[frozenset[str]] = frozenset({_QA_RU, _QA_UZ})
ALL_TAB_LABELS: Final[frozenset[str]] = OBZVON_LABELS | POTENTIAL_LABELS | QA_LABELS


class TabSwitch(CallbackData, prefix="tab"):
    """Inline-tab switch callback (S5c). Payload: tab:obzvon or tab:potential.

    Lives here (not in `call_bot/`) because the only producer is `build_tab_row`
    in this same module. Co-locating producer + payload preserves layering:
    `libs/` MUST NOT depend on `call_bot/`.
    """

    to: ActiveTab


def build_tab_row(
    *,
    active_tab: ActiveTab,
    blocked_tab: ActiveTab | None = None,
) -> list[InlineKeyboardButton]:
    """Two coloured buttons: [📞 Обзвон] [💎 Потенциальные].

    Active tab → style="success" (green); inactive → style="primary" (blue).
    blocked_tab → style="danger" (red) — overrides active/inactive.
    """

    def _style(tab: ActiveTab) -> ButtonStyle:
        if tab == blocked_tab:
            return "danger"
        return "success" if active_tab == tab else "primary"

    obzvon_label = _t(ru=_OBZVON_RU, uz=_OBZVON_UZ)
    potential_label = _t(ru=_POTENTIAL_RU, uz=_POTENTIAL_UZ)
    qa_label = _t(ru=_QA_RU, uz=_QA_UZ)
    return [
        styled_button(
            text=obzvon_label,
            callback_data=TabSwitch(to="obzvon").pack(),
            style=_style("obzvon"),
        ),
        styled_button(
            text=potential_label,
            callback_data=TabSwitch(to="potential").pack(),
            style=_style("potential"),
        ),
        styled_button(
            text=qa_label,
            callback_data=TabSwitch(to="qa").pack(),
            style=_style("qa"),
        ),
    ]


def tab_already_active_popup() -> str:
    return _t(ru="Эта вкладка уже активна", uz="Bu tab allaqachon faol")


def tab_blocked_from_card_popup() -> str:
    return _t(ru="Сначала вернитесь на список", uz="Avval ro'yxatga qayting")
