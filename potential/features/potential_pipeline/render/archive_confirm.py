"""Archive-confirmation card renderer (Phase S6 Phase 8).

Renders the post-archive "В архиве" main-message body + a single
`[◀ К списку]` button. Reuses the existing `PotCard.BACK_TO_LIST` callback so
the trainee returns straight to the saved list page/filter.

Per `docs/potential/archive-flow.md` §"Финал — карточка 'В архиве'":
  * Header is the candidate name (already inside the parent card structure).
  * Body: "🗑 В архиве с DD.MM.YYYY" + "Причина: '...'".
  * Single bottom row: `[◀ К списку]`.

Reads the bilingual reason from `card.final.reason` (already chosen by
`compute_finality` from `payload.reason_ru` or `reason`). Renderer stays
PII-free — `card.contact.name` is part of the existing card header builder.
"""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.render.formatting import (
    format_card_header,
)
from potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)
from potential.models.card_data import PotentialCardData

logger = structlog.get_logger(__name__)

_SEPARATOR = "━━━━━━━━━━━━━━━━━━━━"


def build_archive_confirm_text(card: PotentialCardData) -> str:
    """Header + body for the 'В архиве' confirmation card.

    Falls back to empty strings when `card.final` is absent — the situation
    indicates a programmer bug (caller invoked the renderer without a final
    state), but we render gracefully rather than crashing on the trainee.
    """
    header = format_card_header(card.contact, card.phones)
    archived_iso = card.final.at.isoformat() if card.final is not None else ""
    reason = (card.final.reason if card.final is not None else "") or ""
    body = ArchiveFlowTemplates.confirm_card(
        archived_iso=archived_iso,
        reason=reason,
    )
    return f"{header}\n\n{_SEPARATOR}\n\n{body}"


def build_archive_confirm_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    """Single `[◀ К списку]` row using the existing BACK_TO_LIST callback.

    `contact_id` is unused at the keyboard level (PotCard does not currently
    encode it; BACK_TO_LIST reads `RedisPotentialSession.get_ui_state` for
    page/filter restoration), but we accept it in the signature so callers
    pass card.contact.id explicitly — keeps the call sites uniform with
    other sub-card renderers and ready for a future contact_id-on-card-back
    refactor.
    """
    _ = contact_id
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    ArchiveFlowTemplates.btn_back_to_list(),
                    PotCard(action=CardAction.BACK_TO_LIST).pack(),
                    style="primary",
                ),
            ],
        ],
    )


async def render_archive_confirm(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
) -> None:
    text = build_archive_confirm_text(card)
    kb = build_archive_confirm_keyboard(contact_id=card.contact.id)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode=None,
    )


_pending_archive_confirm_renders: set[asyncio.Task[None]] = set()


def _on_archive_confirm_render_done(task: asyncio.Task[None]) -> None:
    _pending_archive_confirm_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_archive_confirm_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_archive_confirm_render(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_archive_confirm(bot, telegram_id, card, msg_id=msg_id),
        name=f"pot-archive-confirm-{telegram_id}-{card.contact.id}",
    )
    _pending_archive_confirm_renders.add(task)
    task.add_done_callback(_on_archive_confirm_render_done)


async def drain_pending_archive_confirm_renders() -> None:
    if _pending_archive_confirm_renders:
        await asyncio.gather(*_pending_archive_confirm_renders, return_exceptions=True)
