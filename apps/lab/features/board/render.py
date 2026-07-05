"""The ONE board-card render — caption + keyboard per state + panel block.

The lab group is hard-UZ: every render entrypoint calls `force_uz()` so labels
resolve to Uzbek regardless of the actor's Telegram language. Buttons are all
blue (`styled_button(style="primary")`) — no red, no green (green = LAB2
«collected»). Captions mirror design §3.1.
"""

from __future__ import annotations

from typing import Literal

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.panels import panel_block
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from libs.core.date_format import format_day_month
from libs.core.i18n import _lang_var
from libs.telegram.colored_button import styled_button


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
        LabSendStatus.CANCELLED: "❌ ",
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
    if send.status is LabSendStatus.CANCELLED:
        # Generic repaint fallback — the per-reason word is written by
        # SendService.cancel_send at cancel time (1d №6).
        return BoardTemplates.card_line(
            emoji, BoardTemplates.cancelled_by_manager(), date
        )
    return BoardTemplates.card_line(emoji, f"📅 {date}", BoardTemplates.waiting())


def caption(send: LabSend, *, show_panel: bool) -> str:
    base = base_caption(send)
    if send.note_uz:
        # 1c §4.10: the manager's note to the lab rides the card caption.
        base = f"{base}\n\U0001f4dd {send.note_uz}"
    if not show_panel:
        return base
    return f"{base}\n\n{panel_block(send.program)}"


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


def keyboard(
    send: LabSend,
    *,
    show_panel: bool,
    has_topic: bool = False,
) -> InlineKeyboardMarkup:
    force_uz()
    sid = send.id

    list_btn = (
        _btn(BoardTemplates.list_hide(), LabCardAction.LIST_HIDE, sid)
        if show_panel
        else _btn(BoardTemplates.list_show(), LabCardAction.LIST_SHOW, sid)
    )

    if send.status is LabSendStatus.ANNOUNCED:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [list_btn],
                [
                    _btn(BoardTemplates.came(), LabCardAction.ARRIVE, sid),
                    _btn(BoardTemplates.not_came(), LabCardAction.NO_SHOW, sid),
                ],
            ]
        )
    if send.status is LabSendStatus.ARRIVED:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [list_btn, _btn(BoardTemplates.topic(), LabCardAction.TOPIC, sid)]
            ]
        )
    # NO_SHOW (terminal): 📂 only if a topic existed (rebuild history); else none.
    if has_topic:
        return InlineKeyboardMarkup(
            inline_keyboard=[[_btn(BoardTemplates.topic(), LabCardAction.TOPIC, sid)]]
        )
    return InlineKeyboardMarkup(inline_keyboard=[])
