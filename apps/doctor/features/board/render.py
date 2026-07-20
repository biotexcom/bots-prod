"""The doctor board-card render — caption + keyboard + checklist block.

The doctor group is hard-RU: every render entrypoint calls `force_ru()` so labels
resolve to Russian regardless of the actor's Telegram language (parent design
§5.1 family: the dispatch runs inside the lab operator's `uz` context). Buttons
are blue (`styled_button(style="primary")`) except the 📂 Топик button, which
becomes a green (`success`) URL jump-link once the personal topic exists.
"""

from __future__ import annotations

import html
from datetime import date
from typing import Literal, assert_never

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.doctor.features.board.callbacks import DoctorCardAction, DoctorCardCb
from apps.doctor.features.board.templates import DoctorBoardTemplates
from apps.doctor.models.snapshot import CaseRound
from libs.core.date_format import format_day_month
from libs.core.i18n import _lang_var
from libs.doctor_link import DoctorVerdictKind
from libs.lab_link import CollectedSet
from libs.telegram.board_card import (
    PROGRAM_EMOJI,
    PROGRAM_TOPIC_ICON,
    TITLE_MAX,
    card_button_rows,
    compose_topic_title,
    jump_link,
    short_name,
    topic_jump_button,
)
from libs.telegram.colored_button import styled_button

__all__ = [  # names other modules resolve off this render (re-exported from core)
    "PROGRAM_TOPIC_ICON",
    "TITLE_MAX",
    "jump_link",
    "short_name",
]

# The closed set of doctor card surfaces: the board card in the General thread vs
# the pinned passport card inside the girl's personal topic.
type DoctorCardPlace = Literal["board", "topic"]


def force_ru() -> None:
    """The doctor group surface renders in Russian for everyone (D4)."""
    _lang_var.set("ru")


def program_emoji(program: str) -> str:
    """🤰 surrogate · 👑 surrogate+donor · 👶 donor (unknown → 🩺)."""
    return PROGRAM_EMOJI.get(program, "🩺")


def topic_title(
    *,
    passport_name: str | None,
    girl_name: str,
    manager: str | None,
    glyphs: str = "🔵",
) -> str:
    """Personal-topic title `{glyphs} Фамилия И.О. (Manager)`, clamped to 128
    chars. 🔵 = still waiting for the verdict; after ✅ the title wears the
    verdict glyphs (`verdict_glyphs`) so the doctor's topic list reads at a
    glance."""
    force_ru()
    return compose_topic_title(glyphs, short_name(passport_name or girl_name), manager)


def board_caption(*, program: str, girl_name: str, dispatch_date: date) -> str:
    """Board-card caption `{emoji} {girl} · {дата}` — the free field HTML-escaped
    (the caption is sent HTML; ф5 appends a verdict tail additively)."""
    force_ru()
    return (
        f"{program_emoji(program)} {html.escape(girl_name)}"
        f" · {format_day_month(dispatch_date)}"
    )


def _list_toggle_btn(*, case_id: int, expanded: bool) -> InlineKeyboardButton:
    act = DoctorCardAction.LIST_HIDE if expanded else DoctorCardAction.LIST_SHOW
    label = (
        DoctorBoardTemplates.list_hide()
        if expanded
        else DoctorBoardTemplates.list_show()
    )
    return styled_button(
        label, DoctorCardCb(act=act, cid=case_id).pack(), style="primary"
    )


def _topic_btn(*, case_id: int, jump_url: str | None) -> InlineKeyboardButton:
    return topic_jump_button(
        DoctorBoardTemplates.topic_btn(),
        jump_url=jump_url,
        callback_data=DoctorCardCb(act=DoctorCardAction.TOPIC, cid=case_id).pack(),
    )


def card_keyboard(
    *,
    case_id: int,
    place: DoctorCardPlace,
    jump_url: str | None,
    expanded: bool,
) -> InlineKeyboardMarkup:
    """The doctor card keyboard. `place="topic"` omits the 📂 Топик button (the
    card already lives inside the topic); ф4 has no arrival buttons (§4.6-1)."""
    force_ru()
    list_btn = _list_toggle_btn(case_id=case_id, expanded=expanded)
    topic_btn = _topic_btn(case_id=case_id, jump_url=jump_url)
    return InlineKeyboardMarkup(
        inline_keyboard=card_button_rows(list_btn, topic_btn, place=place)
    )


def question_board_keyboard(
    *, case_id: int, jump_url: str | None
) -> InlineKeyboardMarkup:
    """The pre-entry board card's keyboard: ONLY the 📂 jump button (f9 §4.3
    item 7). A question card lists no files, so the 📋 toggle never appears."""
    force_ru()
    return InlineKeyboardMarkup(
        inline_keyboard=[[_topic_btn(case_id=case_id, jump_url=jump_url)]]
    )


def checklist_block(cs: CollectedSet) -> str:
    """The 📋 «loaded» checklist: one `✅ {label_ru}` line per slot with files."""
    force_ru()
    return "\n".join(f"✅ {slot.label_ru}" for slot in cs.slots if slot.files)


# ── ф5 §4.7 → f7 §4.9: the verdict-kind BUTTONS are dead — the kind is
# classified from the team's words alone (the observer). The tail/glyphs and
# the one keyboard derivation below survive; ChosenKind stays only as the
# persisted-snapshot vocabulary (read-both, database.md §19).


def verdict_tail(kind: DoctorVerdictKind, *, has_plan: bool) -> str:
    """The caption tail a decided card wears (§4.8-4): `· 🟢 Подходит` ·
    `· 🟢🤒 Подходит, лечение` · `· 🤒🧪 Лечение и анализы` · `· 🔴 Не подходит`.
    Derived from the RECORDED kind + whether a plan came with it.

    EXHAUSTIVE on purpose (`assert_never`): the old `if/elif` took `kind: str` and
    fell through to «Подходит» for anything it did not recognize — an unknown kind
    painted a REJECTED girl as accepted. A new verdict kind must now fail to
    type-check here rather than default to «fits».
    """
    force_ru()
    match kind:
        case DoctorVerdictKind.REJECTED:
            text = DoctorBoardTemplates.tail_reject()
        case DoctorVerdictKind.CURE_FIRST:
            text = DoctorBoardTemplates.tail_cure()
        case DoctorVerdictKind.APPROVED:
            text = (
                DoctorBoardTemplates.tail_fits_plan()
                if has_plan
                else DoctorBoardTemplates.tail_fits()
            )
        case _:
            assert_never(kind)
    return f"· {text}"


def verdict_glyphs(
    kind: DoctorVerdictKind, *, has_treatment: bool, has_analyses: bool
) -> str:
    """The topic-title glyphs of a decided case (parent §4.6-3): `approved` wears
    the green circle plus what the plan asks for; `cure_first` wears the plan
    only — no circle until he actually approves her; `rejected` is the red one."""
    if kind is DoctorVerdictKind.REJECTED:
        return "🔴"
    parts = "🟢" if kind is DoctorVerdictKind.APPROVED else ""
    if has_treatment:
        parts += "🤒"
    if has_analyses:
        parts += "🧪"
    return parts


def ensure_verdict_keyboard(
    *,
    case_id: int,
    rnd: CaseRound | None,
    committed: bool,
    expanded: bool = False,
) -> InlineKeyboardMarkup:
    """THE one topic-card keyboard derivation (G6) — the first anchor post AND
    the post-sweep rebuild go through it. Since f7 §4.9 it ALWAYS returns the
    📋 toggle only: the kind is classified from words, no button can pronounce.
    `rnd`/`committed` stay in the signature — the callers derive them and a
    future state may branch again; today they are deliberately unread."""
    force_ru()
    _ = (rnd, committed)
    list_btn = _list_toggle_btn(case_id=case_id, expanded=expanded)
    return InlineKeyboardMarkup(inline_keyboard=[[list_btn]])
