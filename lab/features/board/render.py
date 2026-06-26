"""The ONE board-card render — caption + keyboard per state + panel block.

The lab group is hard-UZ: every render entrypoint calls `force_uz()` so labels
resolve to Uzbek regardless of the actor's Telegram language. Buttons are all
blue (`styled_button(style="primary")`) — no red, no green (green = LAB2
«collected»). Captions mirror design §3.1.
"""

from __future__ import annotations

from typing import Literal

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.date_format import format_day_month
from libs.i18n import _lang_var
from libs.telegram.colored_button import styled_button
from lab.features.board.callbacks import LabCardCb
from lab.features.board.panels import panel_block
from lab.features.board.templates import BoardTemplates
from lab.models.enums import LabProgram, LabSendStatus
from lab.models.send import LabSend

type ConfirmKind = Literal["none", "came", "no_show"]


def force_uz() -> None:
    """The lab group surface renders in Uzbek for everyone."""
    _lang_var.set("uz")


def topic_title(send: LabSend) -> str:
    """Personal-topic title (plain text). LAB1 has no name (vision = LAB2):
    status glyph + program glyph + round date."""
    force_uz()
    prefix = {
        LabSendStatus.ARRIVED: "✅ ",
        LabSendStatus.NO_SHOW: "❌ ",
        LabSendStatus.ANNOUNCED: "",
    }[send.status]
    return (
        f"{prefix}{program_emoji(send.program)} "
        f"{format_day_month(send.created_at.date())}"
    )


def program_emoji(program: LabProgram) -> str:
    # LAB1 placeholder — one glyph for every program; per-program glyphs land
    # later. The dict marks where they will diverge.
    return {
        LabProgram.SURROGATE: "🤰",
        LabProgram.SURROGATE_DONOR: "🤰",
        LabProgram.DONOR: "🤰",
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
    return BoardTemplates.card_line(
        emoji, f"📅 {date}", BoardTemplates.waiting()
    )


def caption(send: LabSend, *, show_panel: bool) -> str:
    base = base_caption(send)
    if not show_panel:
        return base
    return f"{base}\n\n{panel_block(send.program)}"


def _btn(text: str, act: str, sid: int) -> InlineKeyboardButton:
    return styled_button(text, LabCardCb(act=act, sid=sid).pack(), style="primary")


def confirm_keyboard(sid: int, kind: Literal["came", "no_show"]) -> InlineKeyboardMarkup:
    """The yes/no confirm row (blue) — needs only the send id, no DB read."""
    force_uz()
    if kind == "came":
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    _btn(BoardTemplates.confirm_came(), "arr_ok", sid),
                    _btn(BoardTemplates.back_no(), "cxl", sid),
                ]
            ]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(BoardTemplates.confirm_not_came(), "nsh_ok", sid),
                _btn(BoardTemplates.back_no(), "cxl", sid),
            ]
        ]
    )


def keyboard(
    send: LabSend,
    *,
    show_panel: bool,
    confirm: ConfirmKind = "none",
    has_topic: bool = False,
) -> InlineKeyboardMarkup:
    force_uz()
    sid = send.id

    if confirm == "came":
        return confirm_keyboard(sid, "came")
    if confirm == "no_show":
        return confirm_keyboard(sid, "no_show")

    list_btn = (
        _btn(BoardTemplates.list_hide(), "lhide", sid)
        if show_panel
        else _btn(BoardTemplates.list_show(), "lshow", sid)
    )

    if send.status is LabSendStatus.ANNOUNCED:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [list_btn],
                [
                    _btn(BoardTemplates.came(), "arr", sid),
                    _btn(BoardTemplates.not_came(), "nsh", sid),
                ],
            ]
        )
    if send.status is LabSendStatus.ARRIVED:
        return InlineKeyboardMarkup(
            inline_keyboard=[[list_btn, _btn(BoardTemplates.topic(), "topic", sid)]]
        )
    # NO_SHOW (terminal): 📂 only if a topic existed (rebuild history); else none.
    if has_topic:
        return InlineKeyboardMarkup(
            inline_keyboard=[[_btn(BoardTemplates.topic(), "topic", sid)]]
        )
    return InlineKeyboardMarkup(inline_keyboard=[])
