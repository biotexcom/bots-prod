"""Sub-card "Ждём месячные" -- text + keyboard + edit + fire-and-forget."""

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
    PeriodSub,
    PeriodSubAction,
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
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.track_state import PeriodState

logger = structlog.get_logger(__name__)


def build_sub_period_text(
    *,
    card: PotentialCardData,
    state: PeriodState,
    now: date,
    error_banner: str = "",
) -> str:
    assert state.expected is not None
    circle = active_circle(state.expected, now)
    body = f"{circle} {format_date_with_relative(ActionIcon.PERIOD.value, state.expected, now)}"
    full_block = format_full_text_block(full_ru=state.full_ru, full_uz=state.full_uz)
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    return f"{header}\n\n{body}{full_block}{error_banner}"


def _btn(
    text: str, action: PeriodSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return styled_button(
        text,
        PeriodSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_period_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    PeriodWaitingTemplates.btn_period_started(),
                    PeriodSubAction.WAITING_START_COKE,
                    contact_id=contact_id,
                ),
                _btn(
                    PeriodWaitingTemplates.btn_reschedule(),
                    PeriodSubAction.WAITING_RESCHEDULE,
                    contact_id=contact_id,
                ),
            ],
            [
                _btn(
                    PeriodWaitingTemplates.btn_back(),
                    PeriodSubAction.WAITING_BACK,
                    contact_id=contact_id,
                ),
                _btn(
                    PeriodWaitingTemplates.btn_refusal(),
                    PeriodSubAction.WAITING_CANCEL,
                    contact_id=contact_id,
                ),
            ],
        ],
    )


async def render_sub_period(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: PeriodState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_period_text(
        card=card,
        state=state,
        now=now or business_today(),
        error_banner=error_banner,
    )
    kb = build_sub_period_keyboard(contact_id=card.contact.id)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_sub_period_renders: set[asyncio.Task[None]] = set()


def _on_sub_period_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_period_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_period_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_period_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: PeriodState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_period(
            bot,
            telegram_id,
            card=card,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-period-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_period_renders.add(task)
    task.add_done_callback(_on_sub_period_render_done)


async def drain_pending_sub_period_renders() -> None:
    if _pending_sub_period_renders:
        await asyncio.gather(*_pending_sub_period_renders, return_exceptions=True)
