"""Submenu 🌙💊 — header + track A lines + period/coke buttons + nav."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from libs.common.time import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    PeriodMenuAction,
    PeriodMenuSub,
    PotCard,
)
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.header import (
    build_main_card_header,
)
from potential.features.potential_pipeline.render.main_card import (
    is_any_track_active,
)
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_lines,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodMenuTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.period_enums import CokeKind, PeriodKind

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
    track_lines = build_track_a_lines(card.track_a, today)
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
    if card.track_a.period_kind == PeriodKind.WAITING:
        return "success"
    return "primary"


def _coke_btn_style(card: PotentialCardData) -> ButtonStyle:
    if card.track_a.coke_kind == CokeKind.ACTIVE:
        return "success"
    return "primary"


def build_sub_track_a_menu_keyboard(
    card: PotentialCardData,
    *,
    webapp_url: str = "",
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
    edit_btn: InlineKeyboardButton | None = None
    if webapp_url:
        edit_btn = InlineKeyboardButton(
            text=MainCardTemplates.btn_edit(),
            web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={card.contact.id}"),
            style="primary",
        )

    archive_style: ButtonStyle = "danger" if is_any_track_active(card) else "primary"
    return_btn = styled_button(
        MainCardTemplates.btn_return_to_queue(),
        PotCard(action=CardAction.RETURN_TO_QUEUE).pack(),
        style=archive_style,
    )
    archive_btn = styled_button(
        MainCardTemplates.btn_archive(),
        PotCard(action=CardAction.ARCHIVE).pack(),
        style=archive_style,
    )

    rows: list[list[InlineKeyboardButton]] = [
        [period_btn, coke_btn],
        [b for b in (back_btn, edit_btn) if b is not None],
        [return_btn, archive_btn],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_sub_track_a_menu(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    webapp_url: str = "",
) -> None:
    text = build_sub_track_a_menu_text(card)
    kb = build_sub_track_a_menu_keyboard(card, webapp_url=webapp_url)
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
    webapp_url: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_track_a_menu(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
            webapp_url=webapp_url,
        ),
        name=f"pot-sub-track-a-menu-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_track_a_menu_renders.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_sub_track_a_menu_renders() -> None:
    if _pending_sub_track_a_menu_renders:
        await asyncio.gather(
            *_pending_sub_track_a_menu_renders, return_exceptions=True
        )
