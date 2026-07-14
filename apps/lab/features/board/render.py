"""The ONE board-card render — caption + keyboard per state + panel block.

The lab group is hard-UZ: every render entrypoint calls `force_uz()` so labels
resolve to Uzbek regardless of the actor's Telegram language. Buttons are blue
(`styled_button(style="primary")`) — except the Mavzu button, which turns into a
green (`success`) URL jump-link once the topic exists. Captions mirror design §3.1.
"""

from __future__ import annotations

from typing import Literal, assert_never

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from libs.core.date_format import format_day_month
from libs.core.i18n import _lang_var
from libs.telegram.colored_button import ButtonStyle, styled_button

# The closed set of card surfaces: the board card in the General thread vs the
# pinned passport card inside the girl's personal topic.
type CardPlace = Literal["board", "topic"]

# Telegram private-supergroup deep-link offset: a `-100…` chat id maps to the
# public c/<internal> form by stripping the -100 prefix (= abs(id) - 10**12).
_SUPERGROUP_OFFSET = 10**12

# Topic icon custom-emoji ids by program (live-probed 2026-07-07 via
# getForumTopicIconStickers). 🤰 for a carrying mother, 👶 for a donor; set at
# topic creation, never changed by arrival status (design §4.12).
PROGRAM_TOPIC_ICON: dict[LabProgram, str] = {
    LabProgram.SURROGATE: "5386609083400856174",
    LabProgram.SURROGATE_DONOR: "5357107601584693888",  # 👑 (ф4, live-probed §4.6-4)
    LabProgram.DONOR: "5377675010259297233",
}


def force_uz() -> None:
    """The lab group surface renders in Uzbek for everyone."""
    _lang_var.set("uz")


def jump_link(group_id: int, thread_id: int) -> str:
    """Deep link into a private-supergroup topic (members only)."""
    internal = abs(group_id) - _SUPERGROUP_OFFSET
    return f"https://t.me/c/{internal}/{thread_id}"


def jump_url_for(group_id: int, send: LabSend) -> str | None:
    """The deep link into a send's personal topic, or None if it has none."""
    if send.topic_thread_id is None:
        return None
    return jump_link(group_id, send.topic_thread_id)


TITLE_MAX = 128  # createForumTopic name limit


def status_glyph(status: LabSendStatus, *, collected: bool) -> str:
    """The topic-title glyph, keyed on arrival status AND slot completeness
    (item 10): ⏳ announced · 🔵 arrived+incomplete · 🟢 arrived+complete ·
    ❌ no-show/cancelled. Total over LabSendStatus — a new member without a branch
    trips `assert_never` at type-check AND runtime (mirrors verdict-coverage)."""
    match status:
        case LabSendStatus.ANNOUNCED:
            return "⏳"
        case LabSendStatus.ARRIVED:
            return "🟢" if collected else "🔵"
        case LabSendStatus.NO_SHOW | LabSendStatus.CANCELLED:
            return "❌"
    assert_never(status)


def short_name(full: str) -> str:
    """`Rahmonova Oygul Anvarovna` → `Rahmonova O.A.` (surname + initials); a
    single token is returned as-is."""
    surname, *rest = full.split()
    if not rest:
        return full
    initials = "".join(f"{token[0].upper()}." for token in rest)
    return f"{surname} {initials}"


def topic_title(
    send: LabSend, *, passport_name: str | None, manager: str | None, collected: bool
) -> str:
    """Personal-topic title: `⏳/🔵/🟢/❌ Фамилия И.О. (Manager)`, clamped to the
    128-char limit. The glyph reads status + completeness (item 10). No passport
    name yet → the round date; no manager → no parenthetical (design §4.12)."""
    force_uz()
    glyph = status_glyph(send.status, collected=collected)
    name = (
        short_name(passport_name)
        if passport_name
        else format_day_month(send.created_at.date())
    )
    title = f"{glyph} {name}"
    if manager:
        title = f"{title} ({manager})"
    return title[:TITLE_MAX]


def program_emoji(program: LabProgram) -> str:
    # 🤰 carrying mother · 👶 donor · 👑 both (ф4 — сурмама+донор = the crown).
    return {
        LabProgram.SURROGATE: "🤰",
        LabProgram.SURROGATE_DONOR: "👑",
        LabProgram.DONOR: "👶",
    }[program]


def _date_str(send: LabSend) -> str:
    return format_day_month(send.created_at.date())


def base_caption(send: LabSend) -> str:
    force_uz()
    emoji = program_emoji(send.program)
    date = _date_str(send)
    if send.status is LabSendStatus.ARRIVED:
        return BoardTemplates.card_line(
            emoji, BoardTemplates.arrived_waiting_results(), date
        )
    if send.status is LabSendStatus.NO_SHOW:
        return BoardTemplates.card_line(emoji, BoardTemplates.not_came(), date)
    if send.status is LabSendStatus.CANCELLED:
        # Generic repaint fallback — the per-reason word is written by
        # SendService.cancel_send at cancel time (1d №6).
        return BoardTemplates.card_line(
            emoji, BoardTemplates.cancelled_by_manager(), date
        )
    return BoardTemplates.card_line(emoji, f"📅 {date}", BoardTemplates.waiting())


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
    # 🟢 URL straight into the live topic when known; else 🔵 callback that
    # (re)creates it and repaints the card (design §4.10).
    if jump_url is not None:
        return styled_button(BoardTemplates.topic(), url=jump_url, style="success")
    return styled_button(
        BoardTemplates.topic(),
        LabCardCb(act=LabCardAction.TOPIC, sid=send.id).pack(),
        style="primary",
    )


def card_keyboard(
    send: LabSend,
    *,
    place: CardPlace,
    expanded: bool,
    collected: bool,
    jump_url: str | None,
    has_topic: bool = False,
) -> InlineKeyboardMarkup:
    """The ONE checklist-card keyboard. `place="topic"` omits the Mavzu button
    (already inside the topic) and scopes its [📋] toggle to the pinned card."""
    force_uz()
    sid = send.id
    list_btn = _list_toggle_btn(
        send, place=place, expanded=expanded, collected=collected
    )
    if place == "topic":
        return InlineKeyboardMarkup(inline_keyboard=[[list_btn]])

    if send.status is LabSendStatus.ANNOUNCED:
        # item 6: the Mavzu button lives on the ANNOUNCED card too — 🟢 URL when the
        # eager topic is live, 🔵 callback (rebuild-on-press) until it lands / on
        # eager-create failure.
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
            inline_keyboard=[[list_btn, _mavzu_btn(send, jump_url=jump_url)]]
        )
    # NO_SHOW (terminal): 📂 only if a topic existed (rebuild history); else none.
    if has_topic:
        return InlineKeyboardMarkup(
            inline_keyboard=[[_mavzu_btn(send, jump_url=jump_url)]]
        )
    return InlineKeyboardMarkup(inline_keyboard=[])
