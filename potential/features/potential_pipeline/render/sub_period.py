"""Sub-card "Ждём месячные" -- text + keyboard + edit + fire-and-forget."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.models.contact import Contact
from libs.common.time import business_today
from libs.i18n import _lang_var, _plural_ru
from libs.telegram.edit_message import edit_message
from potential.common.hints import compute_hint
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.templates.period_templates import (
    WAITING_HINTS_RU,
    WAITING_HINTS_UZ,
    PeriodWaitingTemplates,
)
from potential.models.track_state import PeriodTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY = "%d.%m.%Y"


def _hint(state: PeriodTrackState, now: date) -> str:
    assert state.expected is not None
    days_diff = (state.expected - now).days
    table = WAITING_HINTS_UZ if _lang_var.get() == "uz" else WAITING_HINTS_RU
    return compute_hint(days_diff, table)


def _ext_word(count: int) -> str:
    if _lang_var.get() == "uz":
        return f"{count} marta"
    return f"{count} {_plural_ru(count, 'раз', 'раза', 'раз')}"


def build_sub_period_text(
    *,
    contact: Contact,
    state: PeriodTrackState,
    now: date,
    error_banner: str = "",
) -> str:
    """Phase S13 sub-scope D: `error_banner` is appended verbatim (already
    starts with `\\n\\n`) when the LLM call failed. Empty string in normal
    flow renders the body unchanged.
    """
    assert state.expected is not None
    expected_iso = state.expected.strftime(_DD_MM_YYYY)
    if state.extension_count > 0:
        header = PeriodWaitingTemplates.header_with_extension(
            expected_iso=expected_iso,
            count_word=_ext_word(state.extension_count),
        )
    else:
        header = PeriodWaitingTemplates.header(expected_iso=expected_iso)
    hint = _hint(state, now)
    return f"👩 {contact.name}\n\n{header}\n\n{hint}{error_banner}"


def _btn(
    text: str, action: PeriodSubAction, *, contact_id: int
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=PeriodSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_period_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    PeriodWaitingTemplates.btn_start_coke(),
                    PeriodSubAction.WAITING_START_COKE,
                    contact_id=contact_id,
                )
            ],
            [
                _btn(
                    PeriodWaitingTemplates.btn_reschedule(),
                    PeriodSubAction.WAITING_RESCHEDULE,
                    contact_id=contact_id,
                )
            ],
            [
                _btn(
                    PeriodWaitingTemplates.btn_cancel_action(),
                    PeriodSubAction.WAITING_CANCEL,
                    contact_id=contact_id,
                )
            ],
            [
                _btn(
                    PeriodWaitingTemplates.btn_back(),
                    PeriodSubAction.WAITING_BACK,
                    contact_id=contact_id,
                )
            ],
        ],
    )


async def render_sub_period(
    bot: Bot,
    telegram_id: int,
    *,
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
    now: date | None = None,
    error_banner: str = "",
) -> None:
    text = build_sub_period_text(
        contact=contact,
        state=state,
        now=now or business_today(),
        error_banner=error_banner,
    )
    kb = build_sub_period_keyboard(contact_id=contact.id)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode=None,
    )


_pending_sub_period_renders: set[asyncio.Task[None]] = set()


def _on_sub_period_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_period_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_period_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_period_render(
    bot: Bot,
    telegram_id: int,
    *,
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_period(
            bot,
            telegram_id,
            contact=contact,
            state=state,
            msg_id=msg_id,
            error_banner=error_banner,
        ),
        name=f"pot-sub-period-{telegram_id}-{contact.id}",
    )
    _pending_sub_period_renders.add(task)
    task.add_done_callback(_on_sub_period_render_done)


async def drain_pending_sub_period_renders() -> None:
    if _pending_sub_period_renders:
        await asyncio.gather(*_pending_sub_period_renders, return_exceptions=True)
