"""Sub-card "Финал NEW" — text + keyboard + fire-and-forget (Phase S16b)."""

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
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.header import (
    build_subcard_header,
)
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.features.potential_pipeline.render.track_line import active_circle
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from potential.features.potential_pipeline.templates.track_d import (
    SubFinalNewTemplates,
)
from potential.models.card_data import PotentialCardData

logger = structlog.get_logger(__name__)


def build_sub_final_new_text(
    *,
    card: PotentialCardData,
    now: date | None = None,
    error_banner: str = "",
) -> str:
    if now is None:
        now = business_today()
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    d = card.track_d
    if d.flight_date is not None:
        circle = active_circle(d.flight_date, now)
        body = f"{circle} {format_date_with_relative(ActionIcon.FLIGHT.value, d.flight_date, now)}"
        full_block = format_full_text_block(
            full_ru=d.flight_full_ru,
            full_uz=d.flight_full_uz,
        )
        if full_block:
            body = f"{body}\n{full_block}"
    else:
        body = SubFinalNewTemplates.body()
    return f"{header}\n\n{body}{error_banner}"


def _btn(
    text: str,
    action: TrackDSubAction,
    *,
    contact_id: int,
) -> InlineKeyboardButton:
    return styled_button(
        text,
        TrackDSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_final_new_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = SubFinalNewTemplates
    A = TrackDSubAction
    cid = contact_id
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_flown(), A.FLY_OK, contact_id=cid),
                _btn(t.btn_reschedule(), A.FLY_RESC, contact_id=cid),
            ],
            [
                _btn(t.btn_back(), A.FLY_BACK, contact_id=cid),
                _btn(t.btn_not_flown(), A.FLY_SKIP, contact_id=cid),
            ],
        ],
    )


async def render_sub_final_new(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    error_banner: str = "",
) -> None:
    text = build_sub_final_new_text(card=card, error_banner=error_banner)
    kb = build_sub_final_new_keyboard(contact_id=card.contact.id)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_sub_final_new_renders: set[asyncio.Task[None]] = set()


def _on_sub_final_new_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_final_new_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_final_new_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_final_new_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_final_new(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-final-new-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_final_new_renders.add(task)
    task.add_done_callback(_on_sub_final_new_render_done)


async def drain_pending_sub_final_new_renders() -> None:
    if _pending_sub_final_new_renders:
        await asyncio.gather(
            *_pending_sub_final_new_renders,
            return_exceptions=True,
        )
