"""Sub-card "Пьёт коки" -- text + keyboard + edit + fire-and-forget."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.models.contact import Contact
from libs.common.time import business_today
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.common.hints import compute_hint
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.templates.period_templates import (
    COKE_HINTS_RU,
    COKE_HINTS_UZ,
    CokeActiveTemplates,
)
from potential.models.track_state import PeriodTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY = "%d.%m.%Y"


def _hint(state: PeriodTrackState) -> str:
    table = COKE_HINTS_UZ if _lang_var.get() == "uz" else COKE_HINTS_RU
    return compute_hint(state.coke_day, table)


def build_sub_coke_text(
    *,
    contact: Contact,
    state: PeriodTrackState,
    now: date,
    error_banner: str = "",
) -> str:
    _ = now  # rendering uses state.coke_day, which is already filled by compute_track_a
    assert state.coke_start is not None
    header = CokeActiveTemplates.header(
        start_iso=state.coke_start.strftime(_DD_MM_YYYY),
    )
    return f"👩 {contact.name}\n\n{header}\n{_hint(state)}{error_banner}"


def _btn(
    text: str, action: PeriodSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=PeriodSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_coke_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    CokeActiveTemplates.btn_finish(),
                    PeriodSubAction.COKE_FINISH,
                    contact_id=contact_id,
                )
            ],
            [
                _btn(
                    CokeActiveTemplates.btn_stop(),
                    PeriodSubAction.COKE_STOP,
                    contact_id=contact_id,
                )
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
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_coke_text(
        contact=contact,
        state=state,
        now=now or business_today(),
        error_banner=error_banner,
    )
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=build_sub_coke_keyboard(contact_id=contact.id),
        parse_mode=None,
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
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_coke(
            bot,
            telegram_id,
            contact=contact,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-coke-{telegram_id}-{contact.id}",
    )
    _pending_sub_coke_renders.add(task)
    task.add_done_callback(_on_sub_coke_render_done)


async def drain_pending_sub_coke_renders() -> None:
    if _pending_sub_coke_renders:
        await asyncio.gather(*_pending_sub_coke_renders, return_exceptions=True)
