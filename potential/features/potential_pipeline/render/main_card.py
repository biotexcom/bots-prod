"""Main card renderer -- text + keyboard per mode + fire-and-forget."""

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
    PotCard,
)
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.header import (
    build_main_card_header,
)
from potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_lines,
)
from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_lines,
)
from potential.features.potential_pipeline.render.track_c_line import (
    build_track_c_lines,
)
from potential.features.potential_pipeline.render.track_d_line import (
    build_track_d_lines,
)
from potential.features.potential_pipeline.render.track_line import TrackLine
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import EventType, TrackStateKind
from potential.models.track_state import (
    AnalysisSubstage,
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)

logger = structlog.get_logger(__name__)


def _track_a_label(kind: TrackStateKind) -> str:
    if kind == TrackStateKind.COKE_ACTIVE:
        return MainCardTemplates.btn_coke()
    return MainCardTemplates.btn_period()


def _track_b_label(substage: AnalysisSubstage | None) -> str:
    if substage == "doctor_1st_waiting":
        return MainCardTemplates.btn_doctor_1st()
    if substage == "treatment":
        return MainCardTemplates.btn_treatment()
    if substage == "donor_2nd_waiting":
        return MainCardTemplates.btn_donor_2nd()
    return MainCardTemplates.btn_analyses()


def build_main_card_text(card: PotentialCardData, *, error_banner: str = "") -> str:
    program_type = compute_effective_program(card.contact, card.events)
    header = build_main_card_header(
        card,
        program_type=program_type,
    )
    body = _build_card_body(card)
    return f"{header}\n\n{body}{error_banner}"


def _build_card_body(card: PotentialCardData, *, today: date | None = None) -> str:
    if today is None:
        today = business_today()
    all_lines: list[TrackLine] = []
    all_lines.extend(build_track_a_lines(card.track_a, today))
    all_lines.extend(build_track_b_lines(card.track_b, today))
    all_lines.extend(build_track_c_lines(card.track_c, today))
    all_lines.extend(build_track_d_lines(card.track_d, today))
    all_lines.sort(key=lambda tl: tl.sort_date)
    parts: list[str] = []
    for tl in all_lines:
        accordion = format_full_text_block(full_ru=tl.full_ru, full_uz=tl.full_uz)
        if accordion:
            parts.append(f"{tl.text}\n{accordion}")
        else:
            parts.append(tl.text)
    return "\n".join(parts)


def _btn(text: str, action: CardAction) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text,
        callback_data=PotCard(action=action).pack(),
    )


def _is_doctor_rejected(card: PotentialCardData) -> bool:
    """S14 Rule 1 — Track B closed-negative on the 1st-doctor verdict.

    Detected from track-state, not `card.mode`, so the predicate keeps
    working after Task 5.5 retires the REJECTED enum value.
    """
    track_b = card.track_b
    return (
        track_b.kind == TrackStateKind.CLOSED_NEGATIVE
        and track_b.substage == "doctor_1st"
    )


def _styled_track_btn(
    text: str,
    action: CardAction,
    style: ButtonStyle,
) -> InlineKeyboardButton:
    if style == "primary":
        return _btn(text, action)
    return styled_button(text, PotCard(action=action).pack(), style=style)


def _edit_button(
    contact_id: int,
    webapp_url: str,
) -> InlineKeyboardButton | None:
    """Return the ✏️ Изменить WebApp button, or None when webapp_url is unset.

    Mirrors call_bot's `render_card.build_card_keyboard` `if flags.show_edit
    and webapp_url:` pattern.
    """
    if not webapp_url:
        return None
    return InlineKeyboardButton(
        text=MainCardTemplates.btn_edit(),
        web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={contact_id}"),
    )


def _row(*buttons: InlineKeyboardButton | None) -> list[InlineKeyboardButton]:
    """Drop None buttons so the keyboard stays valid when webapp_url is unset."""
    return [b for b in buttons if b is not None]


def _dif_or_final_label(card: PotentialCardData) -> tuple[str, CardAction]:
    """S16b — toggle [💉 ДИФ] vs [✈️ Вылет] in the keyboard."""
    program = compute_effective_program(card.contact, card.events)
    if program == "surrogate" and card.track_d.dif_phase != "injected":
        return MainCardTemplates.btn_dif(), CardAction.DIF
    return MainCardTemplates.btn_final(), CardAction.FINAL


_CLOSED_KINDS = frozenset(
    {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}
)


def _is_track_abc_active(
    track: PeriodTrackState | AnalysisTrackState | OtherTrackState,
) -> bool:
    return track.kind != TrackStateKind.EMPTY and track.kind not in _CLOSED_KINDS


def is_track_d_active(card: PotentialCardData) -> bool:
    td = card.track_d
    return td.dif_phase == "rescheduled" or td.flight_phase == "rescheduled"


COKE_MIN_FOR_ANALYSES: int = 6


def had_treatment(events: list[CandidateEvent]) -> bool:
    return any(
        e.event_type == EventType.ANALYSIS_RESULT
        and (e.payload or {}).get("verdict") == "treatment_needed"
        for e in events
    )


def analyses_blocked_reason(card: PotentialCardData) -> str | None:
    """Single source of truth for the coke gate blocking logic.

    Used by both the handler (popup) and the render (button style).
    """
    if (
        card.track_b.kind not in _CLOSED_KINDS
        and card.track_b.kind != TrackStateKind.EMPTY
    ):
        return None
    if had_treatment(card.events):
        return None
    if card.track_a.kind != TrackStateKind.COKE_ACTIVE:
        return "no_coke"
    if card.track_a.coke_day < COKE_MIN_FOR_ANALYSES:
        return "too_early"
    return None


def _compute_track_a_style(card: PotentialCardData) -> ButtonStyle:
    if _is_doctor_rejected(card):
        return "danger"
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "danger"
    if _is_track_abc_active(card.track_a):
        return "success"
    return "primary"


def _compute_track_b_style(card: PotentialCardData) -> ButtonStyle:
    if _is_doctor_rejected(card):
        return "danger"
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "danger"
    if _is_track_abc_active(card.track_b):
        return "success"
    if analyses_blocked_reason(card) is not None:
        return "danger"
    return "primary"


def _compute_track_c_style(card: PotentialCardData) -> ButtonStyle:
    if _is_doctor_rejected(card):
        return "danger"
    if (
        _is_track_abc_active(card.track_a)
        or _is_track_abc_active(card.track_b)
        or is_track_d_active(card)
    ):
        return "danger"
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "success"
    return "primary"


def _compute_track_d_style(card: PotentialCardData) -> ButtonStyle:
    if _is_doctor_rejected(card):
        return "danger"
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "danger"
    if not card.finale_preconditions.met:
        return "danger"
    if is_track_d_active(card):
        return "success"
    return "primary"


def is_any_track_active(card: PotentialCardData) -> bool:
    return (
        _is_track_abc_active(card.track_a)
        or _is_track_abc_active(card.track_b)
        or _is_track_abc_active(card.track_c)
        or is_track_d_active(card)
    )


def _archive_callback_buttons(
    card: PotentialCardData,
) -> tuple[InlineKeyboardButton, InlineKeyboardButton]:
    """S17a §1 — archive/callback buttons danger when any track active."""
    if is_any_track_active(card):
        return (
            styled_button(
                MainCardTemplates.btn_return_to_queue(),
                PotCard(action=CardAction.RETURN_TO_QUEUE).pack(),
                style="danger",
            ),
            styled_button(
                MainCardTemplates.btn_archive(),
                PotCard(action=CardAction.ARCHIVE).pack(),
                style="danger",
            ),
        )
    return (
        _btn(MainCardTemplates.btn_return_to_queue(), CardAction.RETURN_TO_QUEUE),
        _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE),
    )


def build_main_card_keyboard(
    card: PotentialCardData,
    *,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    edit_btn = _edit_button(card.contact.id, webapp_url)
    rows: list[list[InlineKeyboardButton]]
    track_b_label = _track_b_label(card.track_b.substage)
    dif_label, dif_action = _dif_or_final_label(card)
    style_a = _compute_track_a_style(card)
    style_b = _compute_track_b_style(card)
    style_c = _compute_track_c_style(card)
    style_d = _compute_track_d_style(card)
    track_a_label = _track_a_label(card.track_a.kind)
    rows = [
        _row(
            _styled_track_btn(track_a_label, CardAction.PERIOD, style_a),
            _styled_track_btn(track_b_label, CardAction.ANALYSES, style_b),
        ),
        _row(
            _styled_track_btn(MainCardTemplates.btn_other(), CardAction.OTHER, style_c),
            _styled_track_btn(dif_label, dif_action, style_d),
        ),
        _row(
            *_archive_callback_buttons(card),
        ),
        _row(
            edit_btn,
            _btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST),
        ),
    ]
    # Drop any fully-empty rows (only relevant if every button on a row is None).
    rows = [r for r in rows if r]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_main_card(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
    webapp_url: str = "",
    error_banner: str = "",
) -> None:
    """Phase S12 §1 — render with `parse_mode=HTML` for `<blockquote>` support.

    Phase S13 §8: `error_banner` appended after the body for the LLM-failure
    surface; default empty string preserves the happy-path render.
    """
    text = build_main_card_text(card, error_banner=error_banner)
    kb = build_main_card_keyboard(card, webapp_url=webapp_url)
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=msg_id,
        text=text,
        reply_markup=kb,
        parse_mode="HTML",
    )


_pending_card_renders: set[asyncio.Task[None]] = set()


def _on_card_render_done(task: asyncio.Task[None]) -> None:
    _pending_card_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_card_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_card_render(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
    webapp_url: str = "",
    error_banner: str = "",
) -> None:
    task = asyncio.create_task(
        render_main_card(
            bot,
            telegram_id,
            card,
            msg_id=msg_id,
            webapp_url=webapp_url,
            error_banner=error_banner,
        ),
        name=f"pot-card-render-{telegram_id}-{card.contact.id}",
    )
    _pending_card_renders.add(task)
    task.add_done_callback(_on_card_render_done)


async def drain_pending_card_renders() -> None:
    if _pending_card_renders:
        await asyncio.gather(*_pending_card_renders, return_exceptions=True)
