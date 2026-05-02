"""Sub-card "Другое" -- text + keyboard + edit + fire-and-forget.

Mirrors `sub_period.py` shape. Header reads description + end_date; dynamic
hint follows `other-flow.md` table (5 buckets keyed on `end_date - now` in
days). Keyboard: 4 rows -- Готово / Перенести / Отменить / Назад. Every
button carries `contact_id` directly in its CallbackData payload (PM-S6-0b).
"""

from __future__ import annotations

import asyncio
import html as _html
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.time import business_today
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.templates.track_c import (
    SubOtherTemplates,
)
from potential.models.track_state import OtherTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY = "%d.%m.%Y"


def _hint_for_state(state: OtherTrackState, now: date) -> str:
    """Pick the bilingual hint based on `end_date - now` (days).

    `state.overdue_days` is `max(0, now - end_date)` -- already non-negative
    even when not overdue. We therefore re-compute the signed delta from
    `end_date` directly to drive the hint table per `other-flow.md`.
    """
    assert state.end_date is not None
    days_diff = (state.end_date - now).days
    if days_diff >= 3:
        return SubOtherTemplates.hint_more_than_3_days(days_diff)
    if 1 <= days_diff <= 2:
        return SubOtherTemplates.hint_1_to_2_days(days_diff)
    if days_diff == 0:
        return SubOtherTemplates.hint_today()
    overdue_n = -days_diff  # always positive in this branch.
    if 1 <= overdue_n <= 7:
        return SubOtherTemplates.hint_overdue_1_to_7(overdue_n)
    return SubOtherTemplates.hint_overdue_8_plus(overdue_n)


def _description_for_lang(state: OtherTrackState) -> str:
    """Pick the bilingual description -- uz when `_lang_var` is "uz"."""
    from libs.i18n import _lang_var

    if _lang_var.get() == "uz":
        return state.description_uz or state.description_ru
    return state.description_ru or state.description_uz


def build_sub_other_text(
    state: OtherTrackState, *, now: date, error_banner: str = ""
) -> str:
    """Render the sub-card body.

    Top line is fixed contact name passed by the caller (renderer wraps the
    text with `👩 {contact.name}`). Body:

        💭 {description} до {end_iso}
        💡 Осталось N дней
        <blockquote expandable>{full_*}</blockquote>  -- S13 §4.1, when present
        {error_banner}                                -- S13 §8, on LLM failure
    """
    assert state.end_date is not None
    end_iso = state.end_date.strftime(_DD_MM_YYYY)
    # S13 review-pr C1: parse_mode="HTML" requires html.escape on every
    # untrusted string at the embedding boundary. `description` is LLM-
    # derived; trainee may have typed `<` / `>` / `&` in the raw text.
    description = _html.escape(_description_for_lang(state))
    if state.extension_count > 0:
        header = SubOtherTemplates.header_with_extension(
            description=description,
            end_iso=end_iso,
            count_word=SubOtherTemplates.extension_count_suffix(
                state.extension_count,
            ),
        )
    else:
        header = SubOtherTemplates.header(
            description=description,
            end_iso=end_iso,
        )
    hint = _hint_for_state(state, now)
    full_block = format_full_text_block(full_ru=state.full_ru, full_uz=state.full_uz)
    body = f"{header}\n\n{hint}"
    if full_block:
        body = f"{body}\n{full_block}"
    return f"{body}{error_banner}"


def _btn(
    text: str, action: TrackCSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=TrackCSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_other_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    cid = contact_id
    A = TrackCSubAction
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(SubOtherTemplates.btn_done(), A.OTHER_DONE, contact_id=cid)],
            [
                _btn(
                    SubOtherTemplates.btn_reschedule(),
                    A.OTHER_RESCHEDULE,
                    contact_id=cid,
                )
            ],
            [_btn(SubOtherTemplates.btn_cancel(), A.OTHER_CANCEL, contact_id=cid)],
            [_btn(SubOtherTemplates.btn_back(), A.OTHER_BACK, contact_id=cid)],
        ],
    )


async def render_sub_other(
    bot: Bot,
    telegram_id: int,
    *,
    contact_id: int,
    contact_name: str,
    state: OtherTrackState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    body = build_sub_other_text(
        state,
        now=now or business_today(),
        error_banner=error_banner,
    )
    # S13 review-pr C1: html.escape contact_name (manager-typed free text).
    text = f"👩 {_html.escape(contact_name or '')}\n\n{body}"
    kb = build_sub_other_keyboard(contact_id=contact_id)
    # S13 §4.1: HTML mode required for `<blockquote expandable>` accordion.
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_sub_other_renders: set[asyncio.Task[None]] = set()


def _on_sub_other_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_other_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_other_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_other_render(
    bot: Bot,
    telegram_id: int,
    *,
    contact_id: int,
    contact_name: str,
    state: OtherTrackState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_other(
            bot,
            telegram_id,
            contact_id=contact_id,
            contact_name=contact_name,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-other-{telegram_id}-{contact_id}",
    )
    _pending_sub_other_renders.add(task)
    task.add_done_callback(_on_sub_other_render_done)


async def drain_pending_sub_other_renders() -> None:
    if _pending_sub_other_renders:
        await asyncio.gather(*_pending_sub_other_renders, return_exceptions=True)


__all__ = [
    "build_sub_other_keyboard",
    "build_sub_other_text",
    "drain_pending_sub_other_renders",
    "fire_and_forget_sub_other_render",
    "render_sub_other",
]
