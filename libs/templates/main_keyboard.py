"""Inline-tab anchor keyboard for the single-chat tab UX (Phase S5c).

Replaces S5b's `ReplyKeyboardMarkup` with three coloured `InlineKeyboardButton`s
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

from libs.core.i18n import _t
from libs.telegram.colored_button import styled_button

if TYPE_CHECKING:
    from libs.telegram.colored_button import ButtonStyle

type ActiveTab = Literal["obzvon", "potential", "qa"]

_OBZVON_RU: Final[str] = "📞"
_OBZVON_UZ: Final[str] = "📞"
_POTENTIAL_RU: Final[str] = "💎"
_POTENTIAL_UZ: Final[str] = "💎"

_QA_RU: Final[str] = "❓"
_QA_UZ: Final[str] = "❓"

OBZVON_LABELS: Final[frozenset[str]] = frozenset({_OBZVON_RU, _OBZVON_UZ})
POTENTIAL_LABELS: Final[frozenset[str]] = frozenset({_POTENTIAL_RU, _POTENTIAL_UZ})
QA_LABELS: Final[frozenset[str]] = frozenset({_QA_RU, _QA_UZ})
ALL_TAB_LABELS: Final[frozenset[str]] = OBZVON_LABELS | POTENTIAL_LABELS | QA_LABELS

# Bug #1: the two tabs painted red while the Обзвон surface is locked
# (a contact card is open OR the add-contact flow is in progress).
LOCKED_TABS: Final[frozenset[ActiveTab]] = frozenset({"potential", "qa"})


class TabSwitch(CallbackData, prefix="tab"):
    """Inline-tab switch callback (S5c). Payload: tab:obzvon, tab:potential, or tab:qa.

    Lives here (not in `call_bot/`) because the only producer is `build_tab_row`
    in this same module. Co-locating producer + payload preserves layering:
    `libs/` MUST NOT depend on `call_bot/`.
    """

    to: ActiveTab


def build_tab_row(
    *,
    active_tab: ActiveTab,
    blocked_tabs: frozenset[ActiveTab] = frozenset(),
    potential_badge: int = 0,
) -> list[InlineKeyboardButton]:
    """Three coloured buttons: [📞] [💎] [❓].

    Active tab → style="success" (green); inactive → style="primary" (blue).
    blocked_tabs → style="danger" (red) — overrides active/inactive.
    `potential_badge` (1d §D-4.8): girls with unread lab messages —
    the 💎 label becomes «💎 💬N». The row stays ONE row (owner-locked).
    """

    def _style(tab: ActiveTab) -> ButtonStyle:
        if tab in blocked_tabs:
            return "danger"
        return "success" if active_tab == tab else "primary"

    obzvon_label = _t(ru=_OBZVON_RU, uz=_OBZVON_UZ)
    potential_label = _t(ru=_POTENTIAL_RU, uz=_POTENTIAL_UZ)
    # Owner 2026-08-18: the 💬N unread badge is retired everywhere — no
    # bot-mediated correspondence exists anymore; `potential_badge` stays
    # accepted so no caller changes.
    del potential_badge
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


def qa_unavailable_popup() -> str:
    return _t(ru="⚠️ Q&A недоступен", uz="⚠️ Q&A mavjud emas")


def owner_tab_unavailable_popup() -> str:
    # Owner sees ONLY the ❓ assistant — a stale obzvon/potential tab tap is
    # rejected with this toast (MCP1 defensive lock).
    return _t(ru="Эта вкладка недоступна", uz="Bu tab mavjud emas")
