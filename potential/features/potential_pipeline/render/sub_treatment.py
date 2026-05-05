"""Sub-card "Лечится" -- treatment-active sub-card with 3 buttons.

Caps the description block at _DESCRIPTION_MAX chars to avoid
MESSAGE_TOO_LONG when a trainee chains many prolongations -- each prolong
appends to treatment_description_*, growth is unbounded.
"""

from __future__ import annotations

import asyncio
import html as _html
from datetime import date
from typing import Final

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.time import business_today
from libs.i18n import _lang_var, _plural_ru
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.header import build_subcard_header
from potential.features.potential_pipeline.templates.analysis_templates import (
    SubTreatmentTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.track_state import AnalysisTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY: Final[str] = "%d.%m.%Y"
_DESCRIPTION_MAX: Final[int] = 2000


def _ext_word(count: int) -> str:
    if _lang_var.get() == "uz":
        return f"{count} marta"
    return f"{count} {_plural_ru(count, 'раз', 'раза', 'раз')}"


def _description_for_lang(state: AnalysisTrackState) -> str:
    """Cap description at 2000 chars with a truncation hint appended."""
    desc = (
        state.treatment_description_uz
        if _lang_var.get() == "uz"
        else state.treatment_description_ru
    )
    if len(desc) <= _DESCRIPTION_MAX:
        return desc
    return desc[:_DESCRIPTION_MAX] + SubTreatmentTemplates.truncation_hint()


def build_sub_treatment_text(
    *,
    card: PotentialCardData,
    state: AnalysisTrackState,
    now: date,
    error_banner: str = "",
) -> str:
    """Phase S14 Rule 14: universal slim 3-line header + treatment body."""
    assert state.treatment_end_date is not None
    end_iso = state.treatment_end_date.strftime(_DD_MM_YYYY)
    # S13 review-pr C1: parse_mode="HTML" requires html.escape on every
    # untrusted string at the embedding boundary. `description` carries
    # LLM-derived text.
    description = _html.escape(_description_for_lang(state))
    if state.treatment_extension_count > 0:
        treatment_block = SubTreatmentTemplates.header_with_extension(
            end_iso=end_iso,
            description=description,
            count_word=_ext_word(state.treatment_extension_count),
        )
    else:
        treatment_block = SubTreatmentTemplates.header(
            end_iso=end_iso,
            description=description,
        )
    _ = now  # urgency now lives in the track-line date, not a hint
    # S13 §4.1: append `<blockquote expandable>{full_*}</blockquote>` after the
    # header when the active treatment's payload carries full-text body.
    full_block = format_full_text_block(
        full_ru=state.full_ru,
        full_uz=state.full_uz,
    )
    header = build_subcard_header(card)
    body = f"{header}\n\n{treatment_block}"
    if full_block:
        body = f"{body}\n{full_block}"
    return f"{body}{error_banner}"


def _btn(
    text: str, action: TrackBSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=TrackBSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_treatment_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    """Phase S14 §7.7 Rule 7: 5-button 2+2+1 layout.

    Row 1: positive/negative pair — [🧪 Пересдача] [❌ Не лечилась]
    Row 2: date actions — [📅 Перенести] [📅 Продлить]
    Row 3: [◀ Назад]
    """
    t = SubTreatmentTemplates
    cid = contact_id
    A = TrackBSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_retake(), A.TREATMENT_RETAKE, contact_id=cid),
                _btn(t.btn_cancel(), A.TREATMENT_CANCEL, contact_id=cid),
            ],
            [
                _btn(t.btn_reschedule(), A.TREATMENT_RESCHEDULE, contact_id=cid),
                _btn(t.btn_prolong(), A.TREATMENT_PROLONG, contact_id=cid),
            ],
            [_btn(t.btn_back(), A.TREATMENT_BACK, contact_id=cid)],
        ],
    )


async def render_sub_treatment(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    state: AnalysisTrackState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_treatment_text(
        card=card,
        state=state,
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
    state: AnalysisTrackState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_treatment(
            bot,
            telegram_id,
            card=card,
            state=state,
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
