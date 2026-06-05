"""Sub-card "Лечится" -- treatment-active sub-card with 3 buttons.

Caps the description block at _DESCRIPTION_MAX chars to avoid
MESSAGE_TOO_LONG when a trainee chains many prolongations -- each prolong
appends to treatment_description_*, growth is unbounded.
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
    TrackBSub,
    TrackBSubAction,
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
from potential.features.potential_pipeline.templates.analysis_templates import (
    SubTreatmentTemplates,
)
from potential.models.card_data import PotentialCardData

logger = structlog.get_logger(__name__)


def build_sub_treatment_text(
    *,
    card: PotentialCardData,
    now: date,
    error_banner: str = "",
) -> str:
    # Bug 5: render from the per-stage treatment fold, not the Track-B state.
    t = card.treatment
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    if t.treatment_end_date is None:
        logger.warning(
            "sub_treatment_no_date",
            contact_id=card.contact.id,
            kind=t.kind.value,
        )
        return f"{header}\n\n{ActionIcon.TREATMENT.value}{error_banner}"
    circle = active_circle(t.treatment_end_date, now)
    body = f"{circle} {format_date_with_relative(ActionIcon.TREATMENT.value, t.treatment_end_date, now)}"
    full_block = format_full_text_block(full_ru=t.full_ru, full_uz=t.full_uz)
    if full_block:
        body = f"{body}\n{full_block}"
    return f"{header}\n\n{body}{error_banner}"


def _btn(
    text: str, action: TrackBSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return styled_button(
        text,
        TrackBSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_treatment_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = SubTreatmentTemplates
    cid = contact_id
    A = TrackBSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_done(), A.TREATMENT_DONE, contact_id=cid),
                _btn(t.btn_prolong(), A.TREATMENT_PROLONG, contact_id=cid),
            ],
            [
                _btn(t.btn_back(), A.TREATMENT_BACK, contact_id=cid),
                _btn(t.btn_cancel(), A.TREATMENT_CANCEL, contact_id=cid),
            ],
        ],
    )


async def render_sub_treatment(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_treatment_text(
        card=card,
        now=now or business_today(),
        error_banner=error_banner,
    )
    # S13 §4.1: HTML mode required for `<blockquote expandable>` accordion.
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=build_sub_treatment_keyboard(contact_id=card.contact.id),
        parse_mode="HTML",
    )


_pending_sub_treatment_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_treatment_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_treatment_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_treatment_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_treatment(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-treatment-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_treatment_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_sub_treatment_renders() -> None:
    if _pending_sub_treatment_renders:
        await asyncio.gather(
            *_pending_sub_treatment_renders,
            return_exceptions=True,
        )
