"""Sub-card for Doctor 1st ACTIVE state (S40 Bug 9).

5 buttons: 🟢 Подходит │ Лечение │ 📅 Перенести │ 🔴 Не подходит │ ◀ Назад —
all BLUE. Layout (owner-fixed): verdicts / reschedule+reject / back alone.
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
from apps.potential.features.potential_pipeline.render.header import (
    build_subcard_header,
)
from apps.potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from apps.potential.features.potential_pipeline.render.track_line import status_circle
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from apps.potential.features.potential_pipeline.templates.doctor_1st_templates import (
    SubDoctor1stTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from libs.core.timezone import business_today
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def build_sub_doctor_1st_text(
    *,
    card: PotentialCardData,
    now: date,
) -> str:
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    d = card.doctor_1st.scheduled_date
    icon = ActionIcon.DOCTOR_1ST.value
    if d is not None:
        circle = status_circle(d, now)
        body = f"{circle} {format_date_with_relative(icon, d, now, warn=True)}"
    else:
        body = icon
    return f"{header}\n\n{body}"


def _btn(
    text: str,
    action: TrackBSubAction,
    *,
    contact_id: int,
) -> InlineKeyboardButton:
    return styled_button(
        text,
        TrackBSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_doctor_1st_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = SubDoctor1stTemplates
    A = TrackBSubAction
    cid = contact_id
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_ok(), A.VERDICT_OK, contact_id=cid),
                _btn(t.btn_treatment(), A.VERDICT_TREATMENT, contact_id=cid),
            ],
            [
                _btn(t.btn_reschedule(), A.DOCTOR1_RESCHEDULE, contact_id=cid),
                _btn(t.btn_rejected(), A.VERDICT_REJECTED, contact_id=cid),
            ],
            [_btn(t.btn_back(), A.RESULT_BACK, contact_id=cid)],
        ],
    )


async def render_sub_doctor_1st(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    now: date | None = None,
) -> None:
    text = build_sub_doctor_1st_text(
        card=card,
        now=now or business_today(),
    )
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=build_sub_doctor_1st_keyboard(contact_id=card.contact.id),
        parse_mode="HTML",
    )


_pending_sub_doctor_1st_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_doctor_1st_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_doctor_1st_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_doctor_1st_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_sub_doctor_1st(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
        ),
        name=f"pot-sub-doctor-1st-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_doctor_1st_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_sub_doctor_1st_renders() -> None:
    if _pending_sub_doctor_1st_renders:
        await asyncio.gather(
            *_pending_sub_doctor_1st_renders,
            return_exceptions=True,
        )
