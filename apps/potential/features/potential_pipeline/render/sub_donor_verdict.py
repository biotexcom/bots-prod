"""Sub-card for the doctor-2nd WAITING_DONOR_VERDICT state (sur+donor).

4 buttons, canonical 2×2: 🟢 Подходит / 📅 Перенести / ◀ Назад /
🔴 Не подходит — all BLUE. Handlers: donor_verdict_ok / donor_verdict_rejected
flows (S15c2) + doctor_reschedule_flow (DONOR_RESCHEDULE).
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
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    SubDonorVerdictTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from libs.core.timezone import business_today
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def build_sub_donor_verdict_text(
    *,
    card: PotentialCardData,
    now: date | None = None,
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
        return f"{header}\n\n{ActionIcon.DOCTOR_2ND.value}"
    body = format_date_with_relative(ActionIcon.DOCTOR_2ND.value, d, now, warn=True)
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


def build_sub_donor_verdict_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = SubDonorVerdictTemplates
    cid = contact_id
    A = TrackBSubAction
    # Canonical 2×2 (doctor-reschedule design §1.3) — all BLUE.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_donor_ok(), A.DONOR_OK, contact_id=cid),
                _btn(t.btn_donor_reschedule(), A.DONOR_RESCHEDULE, contact_id=cid),
            ],
            [
                _btn(t.btn_back(), A.DONOR_BACK, contact_id=cid),
                _btn(t.btn_donor_rejected(), A.DONOR_REJECTED, contact_id=cid),
            ],
        ],
    )


async def render_sub_donor_verdict(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    now: date | None = None,
) -> None:
    text = build_sub_donor_verdict_text(
        card=card,
        now=now or business_today(),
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
) -> None:
    task = asyncio.create_task(
        render_sub_donor_verdict(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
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
