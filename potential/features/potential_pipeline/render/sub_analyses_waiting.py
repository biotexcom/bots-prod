"""Sub-card "Ждём анализы" -- text + keyboard + edit + fire-and-forget.

Shown when Track B is ANALYSIS_ACTIVE with `submitted_at is None` (the
trainee has scheduled the appointment but the contact hasn't shown up yet).
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Final

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.models.contact import Contact
from libs.common.time import business_today
from libs.i18n import _lang_var, _plural_ru
from libs.telegram.edit_message import edit_message
from potential.common.hints import compute_hint
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.templates.analysis_templates import (
    ANALYSES_WAITING_HINTS_RU,
    ANALYSES_WAITING_HINTS_UZ,
    SubAnalysesWaitingTemplates,
)
from potential.models.track_state import AnalysisTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY: Final[str] = "%d.%m.%Y"


def _hint(state: AnalysisTrackState, now: date) -> str:
    assert state.appointment_date is not None
    days_diff = (state.appointment_date - now).days
    table = (
        ANALYSES_WAITING_HINTS_UZ
        if _lang_var.get() == "uz"
        else ANALYSES_WAITING_HINTS_RU
    )
    return compute_hint(days_diff, table)


def _ext_word(count: int) -> str:
    if _lang_var.get() == "uz":
        return f"{count} marta"
    return f"{count} {_plural_ru(count, 'раз', 'раза', 'раз')}"


def build_sub_analyses_waiting_text(
    *,
    contact: Contact,
    state: AnalysisTrackState,
    now: date,
    error_banner: str = "",
) -> str:
    assert state.appointment_date is not None
    appt_iso = state.appointment_date.strftime(_DD_MM_YYYY)
    if state.extension_count > 0:
        header = SubAnalysesWaitingTemplates.header_with_extension(
            appointment_iso=appt_iso,
            count_word=_ext_word(state.extension_count),
            is_retake=state.is_retake,
        )
    else:
        header = SubAnalysesWaitingTemplates.header(
            appointment_iso=appt_iso,
            is_retake=state.is_retake,
        )
    return f"👩 {contact.name}\n\n{header}\n\n{_hint(state, now)}{error_banner}"


def _btn(
    text: str, action: TrackBSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=TrackBSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_analyses_waiting_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    t = SubAnalysesWaitingTemplates
    cid = contact_id
    A = TrackBSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(t.btn_arrived(), A.WAITING_ARRIVED, contact_id=cid)],
            [_btn(t.btn_reschedule(), A.WAITING_RESCHEDULE, contact_id=cid)],
            [_btn(t.btn_no_show(), A.WAITING_NO_SHOW, contact_id=cid)],
            [_btn(t.btn_back(), A.WAITING_BACK, contact_id=cid)],
        ],
    )


async def render_sub_analyses_waiting(
    bot: Bot,
    telegram_id: int,
    *,
    contact: Contact,
    state: AnalysisTrackState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_analyses_waiting_text(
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
        reply_markup=build_sub_analyses_waiting_keyboard(contact_id=contact.id),
        parse_mode=None,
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
    contact: Contact,
    state: AnalysisTrackState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_analyses_waiting(
            bot,
            telegram_id,
            contact=contact,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-analyses-waiting-{telegram_id}-{contact.id}",
    )
    _pending_sub_analyses_waiting_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_sub_analyses_waiting_renders() -> None:
    if _pending_sub_analyses_waiting_renders:
        await asyncio.gather(
            *_pending_sub_analyses_waiting_renders,
            return_exceptions=True,
        )
