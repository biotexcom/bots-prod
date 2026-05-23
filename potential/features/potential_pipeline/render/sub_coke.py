"""Sub-card "Пьёт коки" -- text + keyboard + edit + fire-and-forget."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.time import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.header import build_subcard_header
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.features.potential_pipeline.render.track_a_line import (
    build_coke_track_line,
)
from potential.features.potential_pipeline.templates.period_templates import (
    CokeActiveTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.track_state import CokeState

logger = structlog.get_logger(__name__)


def build_sub_coke_text(
    *,
    card: PotentialCardData,
    state: CokeState,
    now: date,
    error_banner: str = "",
) -> str:
    coke_line = build_coke_track_line(state, now, prev_close=state.prev_close_reason)
    body = coke_line.text if coke_line else ""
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


def build_sub_coke_keyboard(
    *, contact_id: int, extension_count: int = 0
) -> InlineKeyboardMarkup:
    extend_style: ButtonStyle = "danger" if extension_count >= 1 else "primary"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    CokeActiveTemplates.btn_finish(),
                    PeriodSubAction.COKE_FINISH,
                    contact_id=contact_id,
                ),
                styled_button(
                    CokeActiveTemplates.btn_extend(),
                    PeriodSub(
                        action=PeriodSubAction.COKE_EXTEND, contact_id=contact_id
                    ).pack(),
                    style=extend_style,
                ),
            ],
            [
                _btn(
                    CokeActiveTemplates.btn_back(),
                    PeriodSubAction.COKE_BACK,
                    contact_id=contact_id,
                ),
                _btn(
                    CokeActiveTemplates.btn_stop(),
                    PeriodSubAction.COKE_STOP,
                    contact_id=contact_id,
                ),
            ],
        ],
    )


async def render_sub_coke(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: CokeState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_coke_text(
        card=card,
        state=state,
        now=now or business_today(),
        error_banner=error_banner,
    )
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=build_sub_coke_keyboard(
            contact_id=card.contact.id,
            extension_count=state.extension_count,
        ),
        parse_mode="HTML",
    )


_pending_sub_coke_renders: set[asyncio.Task[None]] = set()


def _on_sub_coke_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_coke_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_coke_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_coke_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: CokeState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_coke(
            bot,
            telegram_id,
            card=card,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-coke-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_coke_renders.add(task)
    task.add_done_callback(_on_sub_coke_render_done)


async def drain_pending_sub_coke_renders() -> None:
    if _pending_sub_coke_renders:
        await asyncio.gather(*_pending_sub_coke_renders, return_exceptions=True)
