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
from libs.telegram.colored_button import styled_button

# The closed set of doctor card surfaces: the board card in the General thread vs
# the pinned passport card inside the girl's personal topic.
type DoctorCardPlace = Literal["board", "topic"]

# Telegram private-supergroup deep-link offset (mirrors the lab render).
_SUPERGROUP_OFFSET = 10**12

TITLE_MAX = 128  # createForumTopic name limit

# Topic icon custom-emoji ids by program (keyed by the LabLinkProgram literal;
# born correct for the 👑 сурмама+донор, ф4 §4.6-4).
PROGRAM_TOPIC_ICON: dict[str, str] = {
    "surrogate": "5386609083400856174",  # 🤰
    "surrogate_donor": "5357107601584693888",  # 👑
    "donor": "5377675010259297233",  # 👶
}


def force_ru() -> None:
    """The doctor group surface renders in Russian for everyone (D4)."""
    _lang_var.set("ru")


def program_emoji(program: str) -> str:
    """🤰 surrogate · 👑 surrogate+donor · 👶 donor (unknown → 🩺)."""
    return {"surrogate": "🤰", "surrogate_donor": "👑", "donor": "👶"}.get(
        program, "🩺"
    )


def jump_link(group_id: int, thread_id: int) -> str:
    """Deep link into a private-supergroup topic (members only)."""
    internal = abs(group_id) - _SUPERGROUP_OFFSET
    return f"https://t.me/c/{internal}/{thread_id}"


def short_name(full: str) -> str:
    """`Rahmonova Oygul Anvarovna` → `Rahmonova O.A.`; a single token is as-is."""
    surname, *rest = full.split()
    if not rest:
        return full
    initials = "".join(f"{token[0].upper()}." for token in rest)
    return f"{surname} {initials}"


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
    name = short_name(passport_name or girl_name)
    title = f"{glyphs} {name}"
    if manager:
        title = f"{title} ({manager})"
    return title[:TITLE_MAX]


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
    if jump_url is not None:
        return styled_button(
            DoctorBoardTemplates.topic_btn(), url=jump_url, style="success"
        )
    return styled_button(
        DoctorBoardTemplates.topic_btn(),
        DoctorCardCb(act=DoctorCardAction.TOPIC, cid=case_id).pack(),
        style="primary",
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
    if place == "topic":
        return InlineKeyboardMarkup(inline_keyboard=[[list_btn]])
    return InlineKeyboardMarkup(
        inline_keyboard=[[list_btn, _topic_btn(case_id=case_id, jump_url=jump_url)]]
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
