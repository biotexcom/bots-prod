"""Flow screen text builder — header + context blockquote (S21b §1).

build_flow_screen_text — renders header + optional context blockquote.
make_flow_screen_builder — factory returning AsyncScreenBuilder callback
for TextInputLLMConfig / DatePickerConfig / PreconfirmConfig.
"""

from __future__ import annotations

import html as _html
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb, SaveContext
from libs.i18n import _lang_var
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts
from potential.features.potential_pipeline.render.header import build_subcard_header
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.models.card_data import PotentialCardData
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


def build_flow_screen_text(
    *,
    card: PotentialCardData,
    context_ru: str = "",
    context_uz: str = "",
    program_type: str | None = None,
) -> str:
    if program_type is None:
        program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    lang = _lang_var.get()
    context = context_uz if lang == "uz" else context_ru
    if not context:
        return header
    safe = _html.escape(context)
    return f"{header}\n\n<blockquote expandable><b>{safe}</b></blockquote>"


async def show_stage2_calendar(
    *,
    bot: Bot,
    ctx: SaveContext,
    cancel_label: str,
    card_fetcher: CardFetcher,
    lang: str,
) -> None:
    """Transition a compound flow from stage 1 (text input) to stage 2 (calendar).

    Builds the StyledCalendar, appends a cancel row, fetches the card for
    the flow-screen header (using ctx.short_ru/short_uz as context), and
    edits the original entry message. Used by all compound 2-stage flows
    (text + date) to eliminate the repeated ~15-line block.
    """
    from libs.flows.date_picker import build_calendar

    calendar = build_calendar(lang)
    kb: InlineKeyboardMarkup = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            styled_button(
                cancel_label,
                FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                style="primary",
            ),
        ],
    )
    card = await card_fetcher.fetch_card(
        contact_id=ctx.entity_id,
        telegram_id=ctx.telegram_id,
    )
    header_block = build_flow_screen_text(
        card=card,
        context_ru=ctx.short_ru,
        context_uz=ctx.short_uz,
    )
    text = f"{header_block}\n\n{FlowPrompts.date_picker()}"
    await edit_message(
        bot,
        chat_id=ctx.telegram_id,
        message_id=ctx.entry_msg_id,
        text=text,
        reply_markup=kb,
    )


def make_flow_screen_builder(
    *,
    context_ru: str = "",
    context_uz: str = "",
    context_fn: Callable[[PotentialCardData], tuple[str, str]] | None = None,
) -> Callable[[int, int, Any], Awaitable[str]]:
    async def _builder(
        telegram_id: int,
        entity_id: int,
        container: Any,
    ) -> str:
        try:
            fetcher: CardFetcher = await container.get(CardFetcher)
            card = await fetcher.fetch_card(
                contact_id=entity_id,
                telegram_id=telegram_id,
            )
        except Exception:
            logger.warning(
                "flow_screen_builder_fetch_failed",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            return ""
        if context_fn:
            c_ru, c_uz = context_fn(card)
        else:
            c_ru, c_uz = context_ru, context_uz
        return build_flow_screen_text(
            card=card,
            context_ru=c_ru,
            context_uz=c_uz,
        )

    return _builder
