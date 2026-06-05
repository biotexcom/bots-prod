"""Phase S15c1 §3.3 — sub-card for WAITING_DONOR_VERDICT (sur+donor).

S15c1 emits the buttons but their handlers do not exist yet — S15c2 will
register the flows. Until then, button taps are silently swallowed.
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
from potential.features.potential_pipeline.render.header import (
    build_subcard_header,
)
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    SubDonorVerdictTemplates,
)
from potential.models.card_data import PotentialCardData

logger = structlog.get_logger(__name__)


def build_sub_donor_verdict_text(
    *,
    card: PotentialCardData,
    now: date | None = None,
    error_banner: str = "",
) -> str:
    # Bug 5: the 2nd-doctor waiting screen shows the EXPECTED verdict date —
    # card.doctor_2nd.scheduled_date. The old code read donor_verdict_at, which
    # stays None until close → header-only empty screen (the bug). Body-only
    # render (no accordion): an ACTIVE Doctor2ndState carries no full text.
    if now is None:
        now = business_today()
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    d = card.doctor_2nd.scheduled_date
    if d is None:
        logger.warning(
            "sub_donor_verdict_no_date",
            contact_id=card.contact.id,
            kind=card.doctor_2nd.kind.value,
        )
        return f"{header}\n\n{ActionIcon.DOCTOR_2ND.value}{error_banner}"
    body = format_date_with_relative(ActionIcon.DOCTOR_2ND.value, d, now, warn=True)
    return f"{header}\n\n{body}{error_banner}"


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


def build_sub_donor_verdict_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = SubDonorVerdictTemplates
    cid = contact_id
    A = TrackBSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_donor_ok(), A.DONOR_OK, contact_id=cid),
                _btn(t.btn_donor_rejected(), A.DONOR_REJECTED, contact_id=cid),
            ],
            [_btn(t.btn_back(), A.DONOR_BACK, contact_id=cid)],
        ],
    )


async def render_sub_donor_verdict(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_donor_verdict_text(
        card=card,
        now=now or business_today(),
        error_banner=error_banner,
    )
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=build_sub_donor_verdict_keyboard(contact_id=card.contact.id),
        parse_mode="HTML",
    )


_pending_sub_donor_verdict_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_donor_verdict_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_donor_verdict_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_donor_verdict_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_donor_verdict(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-donor-verdict-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_donor_verdict_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_sub_donor_verdict_renders() -> None:
    if _pending_sub_donor_verdict_renders:
        await asyncio.gather(
            *_pending_sub_donor_verdict_renders,
            return_exceptions=True,
        )
