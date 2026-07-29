"""Submenu (analyses + doctor + treatment).

Header + ALL track lines + 4 stage buttons + nav.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import TYPE_CHECKING

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.potential.features.potential_pipeline.callbacks import (
    AnalysesMenuAction,
    AnalysesMenuSub,
)
from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.header import (
    build_main_card_header,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    analyses_owes_reason,
    build_pending_identity_part,
)
from apps.potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from apps.potential.features.potential_pipeline.render.track_line import (
    build_all_track_lines,
)
from apps.potential.features.potential_pipeline.templates.track_b_menu import (
    TrackBMenuTemplates,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import TrackBStageKind
from libs.core.timezone import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message

if TYPE_CHECKING:
    from apps.potential.services.program_age_block import ProgramAgeBlock

logger = structlog.get_logger(__name__)


def _stage_btn_style(kind: TrackBStageKind) -> ButtonStyle:
    if kind == TrackBStageKind.ACTIVE:
        return "success"
    return "primary"


def _analyses_btn_style(analyses: AnalysesState) -> ButtonStyle:
    """F2-43: the analyses stage button follows the main card — a lab no-show the
    manager has not yet closed with a reason keeps it GREEN
    (`analyses_owes_reason`). Icon named in words: the drift-lock greps prose."""
    if analyses_owes_reason(analyses):
        return "success"
    return _stage_btn_style(analyses.kind)


def _doctor_2nd_btn_style(
    kind: TrackBStageKind, block: ProgramAgeBlock | None
) -> ButtonStyle:
    # fix-3 §4.5E: donor block by age OR the 2nd doctor's rejection.
    if block is not None and block.donor_blocked:
        return "danger"
    return _stage_btn_style(kind)


def _treatment_btn_style(kind: TrackBStageKind) -> ButtonStyle:
    if kind == TrackBStageKind.ACTIVE:
        return "success"
    return "danger"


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
    pending = build_pending_identity_part(card)
    if pending:
        parts.append(pending)
    body = "\n".join(parts)
    if body:
        return f"{header}\n\n{body}"
    return header


def build_sub_track_b_menu_keyboard(
    card: PotentialCardData,
) -> InlineKeyboardMarkup:
    analyses_label = TrackBMenuTemplates.btn_analyses()
    if card.unseen_lab_msgs > 0:
        # 1d §D-4.8: unread lab messages ride the analyses stage button too.
        # fix-2 ledger 8: WITH the number, like every other badge site.
        analyses_label = f"{analyses_label} 💬{card.unseen_lab_msgs}"
    analyses_btn = styled_button(
        analyses_label,
        AnalysesMenuSub(action=AnalysesMenuAction.ANALYSES).pack(),
        style=_analyses_btn_style(card.analyses),
    )
    doctor_1st_label = TrackBMenuTemplates.btn_doctor_1st()
    if card.unseen_doctor_msgs > 0:
        # f7 §4.9-1: unread doctor messages ride the doctor stage button.
        doctor_1st_label = f"{doctor_1st_label} 💬{card.unseen_doctor_msgs}"
    doctor_1st_btn = styled_button(
        doctor_1st_label,
        AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_1ST).pack(),
        style=_stage_btn_style(card.doctor_1st.kind),
    )
    treatment_btn = styled_button(
        TrackBMenuTemplates.btn_treatment(),
        AnalysesMenuSub(action=AnalysesMenuAction.TREATMENT).pack(),
        style=_treatment_btn_style(card.treatment.kind),
    )
    doctor_2nd_btn = styled_button(
        TrackBMenuTemplates.btn_doctor_2nd(),
        AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_2ND).pack(),
        style=_doctor_2nd_btn_style(card.doctor_2nd.kind, card.age_block),
    )
    back_btn = styled_button(
        TrackBMenuTemplates.btn_back(),
        AnalysesMenuSub(action=AnalysesMenuAction.BACK).pack(),
    )
    rows: list[list[InlineKeyboardButton]] = [
        [analyses_btn, doctor_1st_btn],
        [treatment_btn, doctor_2nd_btn],
        [back_btn],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_sub_track_b_menu(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    text = build_sub_track_b_menu_text(card)
    kb = build_sub_track_b_menu_keyboard(card)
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
) -> None:
    task = asyncio.create_task(
        render_sub_track_b_menu(
            bot,
            telegram_id,
            card=card,
            msg_id=msg_id,
        ),
        name=f"pot-sub-track-b-menu-{telegram_id}-{card.contact.id}",
    )
    _pending_sub_track_b_menu_renders.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_sub_track_b_menu_renders() -> None:
    if _pending_sub_track_b_menu_renders:
        await asyncio.gather(*_pending_sub_track_b_menu_renders, return_exceptions=True)
