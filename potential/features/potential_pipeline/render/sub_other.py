"""Sub-card "Другое" -- text + keyboard + edit + fire-and-forget.

Mirrors `sub_period.py` shape. Header reads description + end_date.
Keyboard: 4 rows -- Готово / Перенести / Отменить / Назад. Every button
carries `contact_id` directly in its CallbackData payload (PM-S6-0b).
"""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.time import business_today
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.header import build_subcard_header
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.features.potential_pipeline.render.track_line import active_circle
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from potential.features.potential_pipeline.templates.track_c import (
    SubOtherTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.track_state import OtherTrackState

logger = structlog.get_logger(__name__)


def build_sub_other_text(
    *,
    card: PotentialCardData,
    state: OtherTrackState,
    now: date,
    error_banner: str = "",
) -> str:
    assert state.end_date is not None
    circle = active_circle(state.end_date, now)
    body = f"{circle} {format_date_with_relative(ActionIcon.OTHER.value, state.end_date, now)}"
    full_block = format_full_text_block(full_ru=state.full_ru, full_uz=state.full_uz)
    if full_block:
        body = f"{body}\n{full_block}"
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    return f"{header}\n\n{body}{error_banner}"


def _btn(
    text: str, action: TrackCSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return styled_button(
        text,
        TrackCSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_other_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    cid = contact_id
    A = TrackCSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(SubOtherTemplates.btn_done(), A.OTHER_DONE, contact_id=cid),
                _btn(
                    SubOtherTemplates.btn_reschedule(),
                    A.OTHER_RESCHEDULE,
                    contact_id=cid,
                ),
            ],
            [
                _btn(SubOtherTemplates.btn_back(), A.OTHER_BACK, contact_id=cid),
                _btn(SubOtherTemplates.btn_cancel(), A.OTHER_CANCEL, contact_id=cid),
            ],
        ],
    )


async def render_sub_other(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: OtherTrackState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_other_text(
        card=card,
        state=state,
        now=now or business_today(),
        error_banner=error_banner,
    )
    kb = build_sub_other_keyboard(contact_id=card.contact.id)
    # S13 §4.1: HTML mode required for `<blockquote expandable>` accordion.
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_sub_other_renders: set[asyncio.Task[None]] = set()


def _on_sub_other_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_other_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_other_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_other_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: OtherTrackState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_other(
            bot,
            telegram_id,
            card=card,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-other-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_other_renders.add(task)
    task.add_done_callback(_on_sub_other_render_done)


async def drain_pending_sub_other_renders() -> None:
    if _pending_sub_other_renders:
        await asyncio.gather(*_pending_sub_other_renders, return_exceptions=True)


__all__ = [
    "build_sub_other_keyboard",
    "build_sub_other_text",
    "drain_pending_sub_other_renders",
    "fire_and_forget_sub_other_render",
    "render_sub_other",
]
