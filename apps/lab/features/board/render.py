"""The ONE board-card render — caption + keyboard per state + panel block.

The ROOM decides the language (T28): every render entrypoint calls
`force_lang(<its room's language>)` so labels resolve to that room's language
regardless of the actor's own Telegram setting. A lab holds one room per
language and the same card is painted into each. Buttons are blue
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
from libs.rooms.models import RoomLanguage
from libs.telegram.board_card import (
    PROGRAM_EMOJI,
    PROGRAM_TOPIC_ICON,
    TITLE_MAX,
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

# The closed set of card surfaces: the board card in the General thread vs the
# pinned passport card inside the girl's personal topic.
type CardPlace = Literal["board", "topic"]


# The language the lab-OPERATOR's own surface renders in, until the mirror
# threads a room through it (E3 T35). Every use is a place where the room is not
# yet resolvable — the intake pipeline and the burst collector work from a
# send_id and would each need a DB read to learn their lab. Named, so it greps as
# one decision with a stated lifetime rather than twenty scattered "uz" literals.
OPERATOR_ROOM_LANGUAGE: RoomLanguage = "uz"


def force_lang(language: RoomLanguage) -> None:
    """Render in the ROOM's language — the room decides, not the surface.

    T28. A lab used to have one Uzbek group, so every render pinned `uz` and the
    question never came up. A lab now has one room per language, and the SAME
    card is painted into both: the room an update came from (or the room a card
    is being posted into) is what chooses, and no render reads a global.
    """
    _lang_var.set(language)


def jump_url_for(group_id: int, send: LabSend) -> str | None:
    """The deep link into a send's personal topic, or None if it has none."""
    if send.topic_thread_id is None:
        return None
    return jump_link(group_id, send.topic_thread_id)


def card_url_for(group_id: int, board_message_id: int | None) -> str | None:
    """The deep link back to a send's BOARD card, or None while it has none.

    T32, the twin of `jump_url_for`. Both are `t.me/c/<internal>/<id>` — a forum
    topic IS a message in its chat, so the same link math serves the topic's id
    and the board card's message id, and `jump_link` stays the one place that
    knows the supergroup offset."""
    if board_message_id is None:
        return None
    return jump_link(group_id, board_message_id)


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
    round date; no manager → no parenthetical (design §4.12).

    T28: the LANGUAGE is the caller's — every entrypoint calls `force_lang`
    with its room's before rendering, so a leaf that re-pinned one would
    silently overrule the room it is being painted into."""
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
    """The yes/no confirm row (blue) — needs only the send id, no DB read.

    Language: the caller's (T28) — the press came from one specific room."""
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


def _mavzu_row(jump_url: str | None) -> list[list[InlineKeyboardButton]]:
    """The 📂 row — ALWAYS the green URL, or NO ROW AT ALL (T30).

    The blue create-on-press branch is gone with `LabCardAction.TOPIC`: a send's
    topic is created in every room the moment its surfaces are ensured, so a
    callback offering to create one would be offering to create a SECOND.

    No url therefore means no button, not a button that makes one. That state is
    transient by construction — the watchman's `ensure_send_surface` re-creates
    the topic, and the next repaint brings the green button back — and an absent
    button is honest about it where a blue one would invite a duplicate.
    """
    if jump_url is None:
        return []
    return [[topic_jump_button(BoardTemplates.topic(), jump_url=jump_url)]]


def _card_row(card_url: str | None) -> list[list[InlineKeyboardButton]]:
    """The 🗂 row — the topic card's link BACK to the board card (T32).

    Green URL or nothing, for the same reason the 📂 row is: the board card is
    posted before the topic one, so «no url» is a transient state the next
    repaint closes, and a blue button here could only offer to create a second
    board card."""
    if card_url is None:
        return []
    return [[topic_jump_button(BoardTemplates.card(), jump_url=card_url)]]


def card_keyboard(
    send: LabSend,
    *,
    place: CardPlace,
    collected: bool,
    jump_url: str | None,
    card_url: str | None = None,
) -> InlineKeyboardMarkup:
    """The ONE checklist-card keyboard.

    queue №10: the [📋 Ro'yxat] toggle is GONE — the card is a rich message and
    the CLIENT expands a collapsed group, so there is nothing for the bot to
    toggle and nothing to persist. [📂 Mavzu] therefore takes the top row of its
    own; `place="topic"` never carries it (that card already lives in the topic)
    and carries [🗂 Kartochka] instead — the link BACK to the board card, where
    the arrival buttons are (T32, queue §12 (7)).

    `collected` stays in the signature: the two-rooms phase paints from it, and
    the arrival pair below is the only thing that still varies by status.

    Language: the caller's (T28) — the same card is painted into both rooms
    and each copy is rendered under its own `force_lang`."""
    sid = send.id
    if place == "topic":
        return InlineKeyboardMarkup(inline_keyboard=_card_row(card_url))

    if send.status is LabSendStatus.ANNOUNCED:
        # item 6: the Mavzu button lives on the ANNOUNCED card too, and since T30
        # it is always the 🟢 URL — her topic exists in every room from the moment
        # the send's surfaces are ensured.
        return InlineKeyboardMarkup(
            inline_keyboard=[
                *_mavzu_row(jump_url),
                [
                    _btn(BoardTemplates.came(), LabCardAction.ARRIVE, sid),
                    _btn(BoardTemplates.not_came(), LabCardAction.NO_SHOW, sid),
                ],
            ]
        )
    if send.status is LabSendStatus.ARRIVED:
        return InlineKeyboardMarkup(inline_keyboard=_mavzu_row(jump_url))
    # NO_SHOW / CANCELLED (terminal): the topic is deleted for good — no
    # recreate button, ever (F2-40). A new send gets its own topic.
    return InlineKeyboardMarkup(inline_keyboard=[])
