"""Sub-card "Финал" -- text + keyboard + edit (Phase S6.6).

Shown when the trainee taps `[🏁 Финал]` on a card whose
`card.finale_preconditions.met` is `True` (verified in
`finale.dispatcher.handle_finale_entry`). Surfaces three buttons:
  - `[✅ Попала в программу]` -> `FinaleSub(action=JOINED, contact_id=...)`
  - `[🏁❌ Не попала в программу]` -> `FinaleSub(action=NOT_JOINED, ...)`
  - `[◀ Назад]` -> `FinaleSub(action=BACK, ...)`

Per the consumer-contract pattern (handlers.md §38), `contact_id` is encoded
DIRECTLY in the callback_data so each click resolves the contact without
relying on FSM data — handler entries that follow a SAVE flow that called
`state.clear()` are common, and re-reading `data["contact_id"]` from FSM
would `KeyError` (PM-S6-0b).

Render is awaited by the JOINED handler (terminal card; we want the trainee
to see Mode 4 immediately, NOT a fire-and-forget that may interleave with
the next card-fetch). The dispatcher uses fire-and-forget for the initial
sub-card render only.
"""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.render.header import build_subcard_header
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData

logger = structlog.get_logger(__name__)


def build_sub_finale_text(card: PotentialCardData) -> str:
    """Phase S14 Rule 14: universal slim 3-line header + finale prompt body."""
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    return f"{header}\n\n{MainCardTemplates.sub_finale_prompt()}"


def _btn(
    text: str,
    action: FinalSubAction,
    *,
    contact_id: int,
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=FinalSub(action=action, contact_id=contact_id).pack(),
    )


def build_sub_finale_keyboard(*, contact_id: int) -> InlineKeyboardMarkup:
    """3-row keyboard. Row order matches the flow doc layout (`final-flow.md`)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    MainCardTemplates.btn_finale_joined(),
                    FinalSubAction.JOINED,
                    contact_id=contact_id,
                ),
            ],
            [
                _btn(
                    MainCardTemplates.btn_finale_not_joined(),
                    FinalSubAction.NOT_JOINED,
                    contact_id=contact_id,
                ),
            ],
            [
                _btn(
                    MainCardTemplates.btn_finale_back(),
                    FinalSubAction.BACK,
                    contact_id=contact_id,
                ),
            ],
        ],
    )


async def render_sub_finale(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
) -> None:
    text = build_sub_finale_text(card)
    kb = build_sub_finale_keyboard(contact_id=card.contact.id)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_sub_finale_renders: set[asyncio.Task[None]] = set()


def _on_sub_finale_render_done(task: asyncio.Task[None]) -> None:
    _pending_sub_finale_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_finale_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_finale_render(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
) -> None:
    """Background render for the dispatcher entry (non-terminal write).

    The JOINED handler awaits `render_main_card` directly because Mode 4 is
    terminal — interleaving renders would surface stale state to the trainee.
    """
    task = asyncio.create_task(
        render_sub_finale(bot, telegram_id, card, msg_id=msg_id),
        name=f"pot-sub-finale-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_finale_renders.add(task)
    task.add_done_callback(_on_sub_finale_render_done)


async def drain_pending_sub_finale_renders() -> None:
    """Test helper / shutdown helper — wait for any in-flight renders."""
    if _pending_sub_finale_renders:
        await asyncio.gather(*_pending_sub_finale_renders, return_exceptions=True)
