"""Callback-flow confirmation card renderer (Phase S6 Phase 9).

Renders the post-return-to-queue "↩️ Вернули в обзвон" main-message body + a
single `[◀ К списку]` button. Reuses the existing `PotCard.BACK_TO_LIST`
callback so the trainee returns to the saved list page/filter (the contact is
no longer in the list — she went back into the obzvon queue).

Per `docs/potential/callback-flow.md` §"Финал — карточка 'В обзвоне'":
  * Header is the candidate name (rendered by `format_card_header`).
  * Body: "↩️ Вернули в обзвон DD.MM.YYYY" + "Причина: '...'" +
    "Перезвонят после: DD.MM.YYYY".
  * Single bottom row: `[◀ К списку]`.

The renderer reads the latest `CONTACT_RETURNED_TO_QUEUE` event payload from
`card.events` for the reason text and computes `available_from_iso` from the
event's `created_at + 30 days` (matches `_AVAILABLE_FROM_DAYS` in
`callback_service.py`). `available_from` is NOT in the event payload (single
source of truth -- it lives only on `contacts.available_from`), so we re-derive
it for display rather than re-querying the DB row.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Final

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.i18n import _lang_var
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.render.formatting import (
    format_card_header,
)
from potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import EventType

logger = structlog.get_logger(__name__)

_SEPARATOR: Final[str] = "━━━━━━━━━━━━━━━━━━━━"
_AVAILABLE_FROM_DAYS: Final[int] = 30


def _latest_return_event(card: PotentialCardData) -> CandidateEvent | None:
    """Return the most recent CONTACT_RETURNED_TO_QUEUE event, if any."""
    for ev in reversed(card.events):
        if ev.event_type == EventType.CONTACT_RETURNED_TO_QUEUE:
            return ev
    return None


def build_callback_confirm_text(card: PotentialCardData) -> str:
    """Header + body for the '↩️ Вернули в обзвон' confirmation card.

    Falls back to empty strings when the event is absent — indicates a
    programmer bug (caller invoked the renderer without the txn having
    written), but renders gracefully rather than crashing on the trainee.
    """
    header = format_card_header(card.contact, card.phones)
    event = _latest_return_event(card)
    if event is None:
        reason = ""
        returned_at_iso = ""
        available_from_iso = ""
    else:
        payload = event.payload
        reason_ru = payload.get("reason_ru")
        reason_uz = payload.get("reason_uz")
        # Display the trainee's-language reason; fall back to legacy `reason`
        # field for pre-S4 events.
        lang = _lang_var.get()
        if lang == "uz" and isinstance(reason_uz, str):
            reason = reason_uz
        elif isinstance(reason_ru, str):
            reason = reason_ru
        else:
            legacy = payload.get("reason")
            reason = legacy if isinstance(legacy, str) else ""
        returned_at_iso = event.created_at.date().isoformat()
        available_from_iso = (
            event.created_at.date() + timedelta(days=_AVAILABLE_FROM_DAYS)
        ).isoformat()
    body = CallbackFlowTemplates.confirm_card_text(
        reason=reason,
        available_from_iso=available_from_iso,
        returned_at_iso=returned_at_iso,
    )
    return f"{header}\n\n{_SEPARATOR}\n\n{body}"


def build_callback_confirm_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    """Single `[◀ К списку]` row using the existing BACK_TO_LIST callback.

    `contact_id` is unused at the keyboard level (PotCard doesn't currently
    encode it — BACK_TO_LIST reads `RedisPotentialSession.get_ui_state` for
    page/filter restoration), but accepted in the signature so call sites stay
    uniform with other sub-card renderers.
    """
    _ = contact_id
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    CallbackFlowTemplates.btn_back_to_list(),
                    PotCard(action=CardAction.BACK_TO_LIST).pack(),
                    style="primary",
                ),
            ],
        ],
    )


async def render_callback_confirm(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
) -> None:
    text = build_callback_confirm_text(card)
    kb = build_callback_confirm_keyboard(contact_id=card.contact.id)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode=None,
    )


_pending_callback_confirm_renders: set[asyncio.Task[None]] = set()


def _on_callback_confirm_render_done(task: asyncio.Task[None]) -> None:
    _pending_callback_confirm_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_callback_confirm_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_callback_confirm_render(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_callback_confirm(bot, telegram_id, card, msg_id=msg_id),
        name=f"pot-callback-confirm-{telegram_id}-{card.contact.id}",
    )
    _pending_callback_confirm_renders.add(task)
    task.add_done_callback(_on_callback_confirm_render_done)


async def drain_pending_callback_confirm_renders() -> None:
    if _pending_callback_confirm_renders:
        await asyncio.gather(*_pending_callback_confirm_renders, return_exceptions=True)
