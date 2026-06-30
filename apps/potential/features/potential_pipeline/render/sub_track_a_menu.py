"""Submenu (period + coke) — header + track A lines + period/coke buttons + nav."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.potential.features.potential_pipeline.callbacks import (
    PeriodMenuAction,
    PeriodMenuSub,
)
from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.header import (
    build_main_card_header,
)
from apps.potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from apps.potential.features.potential_pipeline.render.track_line import (
    build_all_track_lines,
)
from apps.potential.features.potential_pipeline.templates.period_templates import (
    PeriodMenuTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.period_enums import CokeKind, PeriodKind
from libs.core.timezone import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def build_sub_track_a_menu_text(
    card: PotentialCardData,
    *,
    today: date | None = None,
) -> str:
    if today is None:
        today = business_today()
    program_type = compute_effective_program(card.contact, card.events)
    header = build_main_card_header(card, program_type=program_type)
    track_lines = build_all_track_lines(card, today)
    parts: list[str] = []
    for tl in track_lines:
        accordion = format_full_text_block(full_ru=tl.full_ru, full_uz=tl.full_uz)
        if accordion:
            parts.append(f"{tl.text}\n{accordion}")
        else:
            parts.append(tl.text)
    body = "\n".join(parts)
    if body:
        return f"{header}\n\n{body}"
    return header


def _period_btn_style(card: PotentialCardData) -> ButtonStyle:
    if card.period.kind == PeriodKind.WAITING:
        return "success"
    return "primary"


def _coke_btn_style(card: PotentialCardData) -> ButtonStyle:
    if card.coke.kind == CokeKind.ACTIVE:
        return "success"
    return "primary"


def build_sub_track_a_menu_keyboard(
    card: PotentialCardData,
) -> InlineKeyboardMarkup:
    period_btn = styled_button(
        PeriodMenuTemplates.btn_period(),
        PeriodMenuSub(action=PeriodMenuAction.PERIOD).pack(),
        style=_period_btn_style(card),
    )
    coke_btn = styled_button(
        PeriodMenuTemplates.btn_coke(),
        PeriodMenuSub(action=PeriodMenuAction.COKE).pack(),
        style=_coke_btn_style(card),
    )
    back_btn = styled_button(
        PeriodMenuTemplates.btn_back(),
        PeriodMenuSub(action=PeriodMenuAction.BACK).pack(),
    )
    rows: list[list[InlineKeyboardButton]] = [
        [period_btn, coke_btn],
        [back_btn],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_sub_track_a_menu(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    text = build_sub_track_a_menu_text(card)
    kb = build_sub_track_a_menu_keyboard(card)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_sub_track_a_menu_renders: set[asyncio.Task[None]] = set()


def _on_done(task: asyncio.Task[None]) -> None:
    _pending_sub_track_a_menu_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_track_a_menu_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_track_a_menu_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_sub_track_a_menu(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
        ),
        name=f"pot-sub-track-a-menu-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_track_a_menu_renders.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_sub_track_a_menu_renders() -> None:
    if _pending_sub_track_a_menu_renders:
        await asyncio.gather(*_pending_sub_track_a_menu_renders, return_exceptions=True)
