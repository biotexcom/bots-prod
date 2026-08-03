"""The ONE board-card render — caption + keyboard per state + panel block.

The lab group is hard-UZ: every render entrypoint calls `force_uz()` so labels
resolve to Uzbek regardless of the actor's Telegram language. Buttons are blue
(`styled_button(style="primary")`) — except the Mavzu button, which turns into a
green (`success`) URL jump-link once the topic exists. Captions mirror design §3.1.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal, assert_never

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from libs.core.date_format import format_day_month
from libs.core.i18n import _lang_var
from libs.core.timezone import TASHKENT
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
from libs.telegram.colored_button import ButtonStyle, styled_button

__all__ = [  # names other modules resolve off this render (re-exported from core)
    "PROGRAM_TOPIC_ICON",
    "TITLE_MAX",
    "jump_link",
    "short_name",
]

# The closed set of card surfaces: the board card in the General thread vs the
# pinned passport card inside the girl's personal topic.
type CardPlace = Literal["board", "topic"]


def force_uz() -> None:
    """The lab group surface renders in Uzbek for everyone."""
    _lang_var.set("uz")


def jump_url_for(group_id: int, send: LabSend) -> str | None:
    """The deep link into a send's personal topic, or None if it has none."""
    if send.topic_thread_id is None:
        return None
    return jump_link(group_id, send.topic_thread_id)


class ClosedGlyph(StrEnum):
    """How a round ENDED, in one mark (lab-one §4.2).

    A closed round keeps its topic for a while now, so the title has to say
    which ending it was — the four are visually distinct on purpose, and
    no-show gets its own 🔴 instead of sharing the manager's ❌.
    """

    RESCHEDULED = "📅"
    CANCELLED = "❌"
    NO_SHOW = "🔴"
    COLLECTED = "🟢"


def status_glyph(
    status: LabSendStatus, *, collected: bool, cancel_reason: str | None = None
) -> str:
    """The topic-title glyph, keyed on arrival status AND slot completeness
    (item 10): ⏳ announced · 🔵 arrived+incomplete · 🟢 arrived+complete ·
    🔴 no-show · 📅 rescheduled · ❌ any other close. Total over LabSendStatus —
    a new member without a branch trips `assert_never` at type-check AND runtime
    (mirrors verdict-coverage)."""
    match status:
        case LabSendStatus.ANNOUNCED:
            return "⏳"
        case LabSendStatus.ARRIVED:
            return ClosedGlyph.COLLECTED.value if collected else "🔵"
        case LabSendStatus.NO_SHOW:
            return ClosedGlyph.NO_SHOW.value
        case LabSendStatus.CANCELLED:
            return (
                ClosedGlyph.RESCHEDULED.value
                if cancel_reason == "rescheduled"
                else ClosedGlyph.CANCELLED.value
            )
    assert_never(status)


def topic_title(
    send: LabSend,
    *,
    passport_name: str | None,
    manager: str | None,
    collected: bool,
    cancel_reason: str | None = None,
) -> str:
    """Personal-topic title: `⏳/🔵/🟢/🔴/📅/❌ Фамилия И.О. (Manager)`, clamped to
    the 128-char limit. The glyph reads status + completeness (item 10) and, for
    a closed round, HOW it closed (lab-one §4.2). No passport name yet → the
    round date; no manager → no parenthetical (design §4.12)."""
    force_uz()
    glyph = status_glyph(send.status, collected=collected, cancel_reason=cancel_reason)
    name = (
        short_name(passport_name)
        if passport_name
        # timezone.md #1: manager-facing day → Tashkent, never the UTC date
        else format_day_month(send.created_at.astimezone(TASHKENT).date())
    )
    return compose_topic_title(glyph, name, manager)


def program_emoji(program: LabProgram) -> str:
    """The lab card's program glyph — 🤰 carrying mother · 👶 donor · 👑 both.

    Total over the lab enum (no unknown fallback — the doctor's is 🩺). fix-6
    T2b briefly replaced this with one neutral mark; the owner asked for the
    per-program emoji BACK on 2026-07-28, so lab STAFF see it while the strip
    on the BRAIN-facing prompt surfaces (dialog PLACE line, intake STATE)
    stands — the operator brain still never learns her program.
    """
    return PROGRAM_EMOJI[program]


def _btn(text: str, act: LabCardAction, sid: int) -> InlineKeyboardButton:
    return styled_button(text, LabCardCb(act=act, sid=sid).pack(), style="primary")


def confirm_keyboard(
    sid: int, kind: Literal["came", "no_show"]
) -> InlineKeyboardMarkup:
    """The yes/no confirm row (blue) — needs only the send id, no DB read."""
    force_uz()
    if kind == "came":
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    _btn(BoardTemplates.confirm_came(), LabCardAction.ARRIVE_OK, sid),
                    _btn(BoardTemplates.back_no(), LabCardAction.CANCEL, sid),
                ]
            ]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(BoardTemplates.confirm_not_came(), LabCardAction.NO_SHOW_OK, sid),
                _btn(BoardTemplates.back_no(), LabCardAction.CANCEL, sid),
            ]
        ]
    )


def _list_toggle_btn(
    send: LabSend, *, place: CardPlace, expanded: bool, collected: bool
) -> InlineKeyboardButton:
    if place == "board":
        act = LabCardAction.LIST_HIDE if expanded else LabCardAction.LIST_SHOW
    else:
        act = (
            LabCardAction.TOPIC_LIST_HIDE if expanded else LabCardAction.TOPIC_LIST_SHOW
        )
    label = BoardTemplates.list_hide() if expanded else BoardTemplates.list_show()
    # Green [📋] once the girl's panel is complete (design §4.11B).
    style: ButtonStyle = "success" if collected else "primary"
    return styled_button(label, LabCardCb(act=act, sid=send.id).pack(), style=style)


def _mavzu_btn(send: LabSend, *, jump_url: str | None) -> InlineKeyboardButton:
    return topic_jump_button(
        BoardTemplates.topic(),
        jump_url=jump_url,
        callback_data=LabCardCb(act=LabCardAction.TOPIC, sid=send.id).pack(),
    )


def card_keyboard(
    send: LabSend,
    *,
    place: CardPlace,
    expanded: bool,
    collected: bool,
    jump_url: str | None,
) -> InlineKeyboardMarkup:
    """The ONE checklist-card keyboard. `place="topic"` omits the Mavzu button
    (already inside the topic) and scopes its [📋] toggle to the pinned card."""
    force_uz()
    sid = send.id
    list_btn = _list_toggle_btn(
        send, place=place, expanded=expanded, collected=collected
    )
    if place == "topic":
        return InlineKeyboardMarkup(
            inline_keyboard=card_button_rows(list_btn, None, place="topic")
        )

    if send.status is LabSendStatus.ANNOUNCED:
        # item 6: the Mavzu button lives on the ANNOUNCED card too — 🟢 URL when an
        # earlier lazy trigger (F2-32) already opened the topic (e.g. a delivered
        # question before arrival), 🔵 callback (rebuild-on-press) otherwise.
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [list_btn, _mavzu_btn(send, jump_url=jump_url)],
                [
                    _btn(BoardTemplates.came(), LabCardAction.ARRIVE, sid),
                    _btn(BoardTemplates.not_came(), LabCardAction.NO_SHOW, sid),
                ],
            ]
        )
    if send.status is LabSendStatus.ARRIVED:
        return InlineKeyboardMarkup(
            inline_keyboard=card_button_rows(
                list_btn, _mavzu_btn(send, jump_url=jump_url), place="board"
            )
        )
    # NO_SHOW / CANCELLED (terminal): the topic is deleted for good — no
    # recreate button, ever (F2-40). A new send gets its own topic.
    return InlineKeyboardMarkup(inline_keyboard=[])
