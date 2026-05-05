"""Sub-card "Ждём результат анализов" -- 3-verdict buttons.

Shown when Track B is ANALYSIS_ACTIVE with `submitted_at is not None`
(the trainee marked ✅ Пришла; now waiting for the lab verdict).
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Final

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.time import business_today
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.header import build_subcard_header
from potential.features.potential_pipeline.templates.analysis_templates import (
    SubAnalysesResultTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.track_state import AnalysisTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY: Final[str] = "%d.%m.%Y"


def build_sub_analyses_result_text(
    *,
    card: PotentialCardData,
    state: AnalysisTrackState,
    now: date,
    error_banner: str = "",
) -> str:
    """Phase S14 Rule 14: universal slim 3-line header + result body."""
    assert state.submitted_at is not None
    _ = now  # urgency now lives in the track-line date, not a hint
    body = SubAnalysesResultTemplates.header_submitted(
        submitted_iso=state.submitted_at.strftime(_DD_MM_YYYY),
        is_retake=state.is_retake,
    )
    header = build_subcard_header(card)
    return f"{header}\n\n{body}{error_banner}"


def _btn(
    text: str, action: TrackBSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=TrackBSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_analyses_result_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    """Phase S14 §7.7 Rule 6: 5-button 2+2+1 layout.

    Row 1: positive/negative pair — [✅ Подходит] [❌ Не подошла]
    Row 2: secondary actions — [🤒 Лечение] [📅 Перенести]
    Row 3: [◀ Назад]
    """
    t = SubAnalysesResultTemplates
    cid = contact_id
    A = TrackBSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_verdict_ok(), A.VERDICT_OK, contact_id=cid),
                _btn(t.btn_verdict_rejected(), A.VERDICT_REJECTED, contact_id=cid),
            ],
            [
                _btn(t.btn_verdict_treatment(), A.VERDICT_TREATMENT, contact_id=cid),
                _btn(t.btn_reschedule(), A.RESULT_RESCHEDULE, contact_id=cid),
            ],
            [_btn(t.btn_back(), A.RESULT_BACK, contact_id=cid)],
        ],
    )


async def render_sub_analyses_result(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: AnalysisTrackState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_analyses_result_text(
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
        reply_markup=build_sub_analyses_result_keyboard(contact_id=card.contact.id),
        parse_mode="HTML",
    )


_pending_sub_analyses_result_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_analyses_result_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_analyses_result_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_analyses_result_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: AnalysisTrackState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_analyses_result(
            bot,
            telegram_id,
            card=card,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-analyses-result-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_analyses_result_renders.add(task)
    task.add_done_callback(_on_render_done)


async def drain_pending_sub_analyses_result_renders() -> None:
    if _pending_sub_analyses_result_renders:
        await asyncio.gather(
            *_pending_sub_analyses_result_renders,
            return_exceptions=True,
        )
