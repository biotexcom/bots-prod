"""Sub-card "Пьёт коки" -- text + keyboard + edit + fire-and-forget."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.time import business_today
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.header import build_subcard_header
from potential.features.potential_pipeline.templates.period_templates import (
    CokeActiveTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.track_state import PeriodTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY = "%d.%m.%Y"


def build_sub_coke_text(
    *,
    card: PotentialCardData,
    state: PeriodTrackState,
    now: date,
    error_banner: str = "",
) -> str:
    """Phase S14 Rule 14: universal slim 3-line header + body."""
    _ = now  # urgency now lives in the track-line date, not a hint
    assert state.coke_start is not None
    body = CokeActiveTemplates.header(
        start_iso=state.coke_start.strftime(_DD_MM_YYYY),
    )
    header = build_subcard_header(card)
    return f"{header}\n\n{body}{error_banner}"


def _btn(
    text: str, action: PeriodSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=PeriodSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_coke_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    """Phase S14 §7.7 Rule 6: 5-button 2+2+1 layout.

    Row 1: positive/negative pair — [✅ Закончила курс] [❌ Перестала пить]
    Row 2: date actions — [📅 Перенести] [📅 Продлить]
        - Перенести = move current cycle's end to a later date (Phase 10).
        - Продлить = start a NEW coke cycle, e.g. doctor prescribed a second
          pack; counter resets to 1/21 on the next render (Phase 11.1).
    Row 3: [◀ Назад]
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    CokeActiveTemplates.btn_finish(),
                    PeriodSubAction.COKE_FINISH,
                    contact_id=contact_id,
                ),
                _btn(
                    CokeActiveTemplates.btn_stop(),
                    PeriodSubAction.COKE_STOP,
                    contact_id=contact_id,
                ),
            ],
            [
                _btn(
                    CokeActiveTemplates.btn_reschedule(),
                    PeriodSubAction.COKE_RESCHEDULE,
                    contact_id=contact_id,
                ),
                _btn(
                    CokeActiveTemplates.btn_extend(),
                    PeriodSubAction.COKE_EXTEND,
                    contact_id=contact_id,
                ),
            ],
            [
                _btn(
                    CokeActiveTemplates.btn_back(),
                    PeriodSubAction.COKE_BACK,
                    contact_id=contact_id,
                )
            ],
        ],
    )


async def render_sub_coke(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: PeriodTrackState,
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
        reply_markup=build_sub_coke_keyboard(contact_id=card.contact.id),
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
    state: PeriodTrackState,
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
