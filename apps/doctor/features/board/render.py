"""The doctor board-card render — caption + keyboard + checklist block.

The doctor group is hard-RU: every render entrypoint calls `force_ru()` so labels
resolve to Russian regardless of the actor's Telegram language (parent design
§5.1 family: the dispatch runs inside the lab operator's uz context — the
dispatch runs inside the lab operator's `uz` context). Buttons are blue
(`styled_button(style="primary")`) except the 📂 Топик button, which becomes a
green (`success`) URL jump-link once the personal topic exists.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import date
from typing import Literal, assert_never

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.doctor.features.board.callbacks import (
    DoctorCardAction,
    DoctorCardCb,
    DoctorVerdictAction,
    DoctorVerdictCb,
)
from apps.doctor.features.board.templates import DoctorBoardTemplates
from apps.doctor.models.enums import ChosenKind
from apps.doctor.models.snapshot import CaseRound
from libs.core.date_format import format_day_month
from libs.core.i18n import _lang_var
from libs.doctor_link import DoctorVerdictKind
from libs.lab_link import CollectedSet
from libs.telegram.colored_button import ButtonStyle, styled_button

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


# ── ф5: the verdict-kind machine on the girl's TOPIC card (§4.7) ─────────────

# The 4 buttons collapse into the 3-valued event kind: «подходит» and «подходит
# + лечение» are both `approved` — the plan is what distinguishes them.
_CHOICE_TO_KIND: dict[ChosenKind, DoctorVerdictKind] = {
    ChosenKind.APPROVED: DoctorVerdictKind.APPROVED,
    ChosenKind.APPROVED_WITH_PLAN: DoctorVerdictKind.APPROVED,
    ChosenKind.CURE_FIRST: DoctorVerdictKind.CURE_FIRST,
    ChosenKind.REJECTED: DoctorVerdictKind.REJECTED,
}

_KIND_LABEL: dict[ChosenKind, Callable[[], str]] = {
    ChosenKind.APPROVED: DoctorBoardTemplates.kind_fits,
    ChosenKind.APPROVED_WITH_PLAN: DoctorBoardTemplates.kind_fits_plan,
    ChosenKind.CURE_FIRST: DoctorBoardTemplates.kind_cure,
    ChosenKind.REJECTED: DoctorBoardTemplates.kind_reject,
}

_CONFIRM_LABEL: dict[ChosenKind, Callable[[], str]] = {
    ChosenKind.APPROVED: DoctorBoardTemplates.confirm_fits,
    ChosenKind.APPROVED_WITH_PLAN: DoctorBoardTemplates.confirm_fits_plan,
    ChosenKind.CURE_FIRST: DoctorBoardTemplates.confirm_cure,
    ChosenKind.REJECTED: DoctorBoardTemplates.confirm_reject,
}

# The two «подходит» buttons are green; cure/reject stay blue (parent §4.7-1).
_KIND_STYLE: dict[ChosenKind, ButtonStyle] = {
    ChosenKind.APPROVED: "success",
    ChosenKind.APPROVED_WITH_PLAN: "success",
    ChosenKind.CURE_FIRST: "primary",
    ChosenKind.REJECTED: "primary",
}


def kind_for_choice(choice: ChosenKind) -> DoctorVerdictKind:
    """The event kind behind a tapped button (§4.7 merge — both approvals)."""
    return _CHOICE_TO_KIND[choice]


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


def _verdict_btn(
    *, case_id: int, choice: ChosenKind, act: DoctorVerdictAction, label: str
) -> InlineKeyboardButton:
    return styled_button(
        label,
        DoctorVerdictCb(act=act, kind=choice, cid=case_id).pack(),
        style=_KIND_STYLE[choice],
    )


def ensure_verdict_keyboard(
    *,
    case_id: int,
    rnd: CaseRound | None,
    committed: bool,
    pending_choice: ChosenKind | None = None,
    expanded: bool = False,
) -> InlineKeyboardMarkup:
    """THE one topic-card keyboard derivation (G6) — used by the tap handlers,
    the first anchor post AND the post-sweep rebuild, so a decided case can never
    resurrect its kind buttons.

    States (parent §4.7-1): committed → [📋] only (4) · a pending tap → [📋] +
    the naming confirm row (2, transient — tap path only) · a chosen kind on the
    round → [📋] (3) · otherwise → [📋] + the four kinds (1).
    """
    force_ru()
    list_btn = _list_toggle_btn(case_id=case_id, expanded=expanded)
    if committed or (pending_choice is None and rnd is not None and rnd.chosen_kind):
        return InlineKeyboardMarkup(inline_keyboard=[[list_btn]])
    if pending_choice is not None:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [list_btn],
                [
                    _verdict_btn(
                        case_id=case_id,
                        choice=pending_choice,
                        act=DoctorVerdictAction.CONFIRM,
                        label=_CONFIRM_LABEL[pending_choice](),
                    ),
                    styled_button(
                        DoctorBoardTemplates.confirm_no(),
                        DoctorVerdictCb(
                            act=DoctorVerdictAction.BACK,
                            kind=pending_choice,
                            cid=case_id,
                        ).pack(),
                        style="primary",
                    ),
                ],
            ]
        )
    rows = [
        [ChosenKind.APPROVED, ChosenKind.APPROVED_WITH_PLAN],
        [ChosenKind.CURE_FIRST, ChosenKind.REJECTED],
    ]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [list_btn],
            *[
                [
                    _verdict_btn(
                        case_id=case_id,
                        choice=choice,
                        act=DoctorVerdictAction.CHOOSE,
                        label=_KIND_LABEL[choice](),
                    )
                    for choice in row
                ]
                for row in rows
            ],
        ]
    )
