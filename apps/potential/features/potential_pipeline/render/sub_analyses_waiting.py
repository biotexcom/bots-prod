"""Sub-card "Ждём анализы" -- text + keyboard + edit + fire-and-forget.

Shown when Track B is ANALYSIS_ACTIVE with `submitted_at is None` (the
trainee has scheduled the appointment but the contact hasn't shown up yet).
"""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.header import (
    build_subcard_header,
)
from apps.potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from apps.potential.features.potential_pipeline.render.track_line import active_circle
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    SubAnalysesWaitingTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from libs.core.timezone import business_today
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def build_sub_analyses_waiting_text(
    *,
    card: PotentialCardData,
    now: date,
) -> str:
    # Bug 5: render from the per-stage analyses fold, not the diverged Track-B
    # state that callers used to thread through `state=`.
    a = card.analyses
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    if a.appointment_date is None:
        logger.warning(
            "sub_analyses_waiting_no_date",
            contact_id=card.contact.id,
            kind=a.kind.value,
        )
        return f"{header}\n\n{ActionIcon.ANALYSES.value}"
    circle = active_circle(a.appointment_date, now)
    icon = ActionIcon.ANALYSES.value
    body = f"{circle} {format_date_with_relative(icon, a.appointment_date, now)}"
    full_block = format_full_text_block(full_ru=a.full_ru, full_uz=a.full_uz)
    return f"{header}\n\n{body}{full_block}"


def _btn(
    text: str, action: TrackBSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return styled_button(
        text,
        TrackBSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_analyses_waiting_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = SubAnalysesWaitingTemplates
    cid = contact_id
    A = TrackBSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_arrived(), A.WAITING_ARRIVED, contact_id=cid),
                _btn(t.btn_reschedule(), A.WAITING_RESCHEDULE, contact_id=cid),
            ],
            [
                _btn(t.btn_back(), A.WAITING_BACK, contact_id=cid),
                _btn(t.btn_no_show(), A.WAITING_NO_SHOW, contact_id=cid),
            ],
        ],
    )


async def render_sub_analyses_waiting(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    now: date | None = None,
) -> None:
    text = build_sub_analyses_waiting_text(
        card=card,
        now=now or business_today(),
    )
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=build_sub_analyses_waiting_keyboard(contact_id=card.contact.id),
        parse_mode="HTML",
    )


_pending_sub_analyses_waiting_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_analyses_waiting_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_analyses_waiting_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_analyses_waiting_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_sub_analyses_waiting(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
        ),
        name=f"pot-sub-analyses-waiting-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_analyses_waiting_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_sub_analyses_waiting_renders() -> None:
    if _pending_sub_analyses_waiting_renders:
        await asyncio.gather(
            *_pending_sub_analyses_waiting_renders,
            return_exceptions=True,
        )
