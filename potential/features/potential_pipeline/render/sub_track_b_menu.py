"""Submenu 🧪🥼🤒 — header + ALL track lines + 4 stage buttons + nav."""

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
    AnalysesMenuAction,
    AnalysesMenuSub,
    CardAction,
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
from potential.features.potential_pipeline.render.track_line import (
    build_all_track_lines,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.features.potential_pipeline.templates.track_b_menu import (
    TrackBMenuTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import TrackBStageKind

logger = structlog.get_logger(__name__)


def _stage_btn_style(kind: TrackBStageKind) -> ButtonStyle:
    if kind == TrackBStageKind.ACTIVE:
        return "success"
    return "primary"


def build_sub_track_b_menu_text(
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


def build_sub_track_b_menu_keyboard(
    card: PotentialCardData,
    *,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    tb = card.track_b
    analyses_btn = styled_button(
        TrackBMenuTemplates.btn_analyses(),
        AnalysesMenuSub(action=AnalysesMenuAction.ANALYSES).pack(),
        style=_stage_btn_style(tb.analyses_kind),
    )
    doctor_1st_btn = styled_button(
        TrackBMenuTemplates.btn_doctor_1st(),
        AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_1ST).pack(),
        style=_stage_btn_style(tb.doctor_1st_kind),
    )
    treatment_btn = styled_button(
        TrackBMenuTemplates.btn_treatment(),
        AnalysesMenuSub(action=AnalysesMenuAction.TREATMENT).pack(),
        style=_stage_btn_style(tb.treatment_kind),
    )
    doctor_2nd_btn = styled_button(
        TrackBMenuTemplates.btn_doctor_2nd(),
        AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_2ND).pack(),
        style=_stage_btn_style(tb.doctor_2nd_kind),
    )
    back_btn = styled_button(
        TrackBMenuTemplates.btn_back(),
        AnalysesMenuSub(action=AnalysesMenuAction.BACK).pack(),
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
        [analyses_btn, doctor_1st_btn],
        [treatment_btn, doctor_2nd_btn],
        [b for b in (back_btn, edit_btn) if b is not None],
        [return_btn, archive_btn],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_sub_track_b_menu(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    webapp_url: str = "",
) -> None:
    text = build_sub_track_b_menu_text(card)
    kb = build_sub_track_b_menu_keyboard(card, webapp_url=webapp_url)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_sub_track_b_menu_renders: set[asyncio.Task[None]] = set()


def _on_done(task: asyncio.Task[None]) -> None:
    _pending_sub_track_b_menu_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_track_b_menu_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_track_b_menu_render(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
    webapp_url: str = "",
) -> None:
    task = asyncio.create_task(
        render_sub_track_b_menu(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
            webapp_url=webapp_url,
        ),
        name=f"pot-sub-track-b-menu-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_track_b_menu_renders.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_sub_track_b_menu_renders() -> None:
    if _pending_sub_track_b_menu_renders:
        await asyncio.gather(
            *_pending_sub_track_b_menu_renders, return_exceptions=True
        )
