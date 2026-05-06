"""Main card renderer -- text + keyboard per mode + fire-and-forget."""

from __future__ import annotations

import asyncio
from typing import Literal

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from libs.common.time import business_today
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    CardDrillDown,
    DrillAction,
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
    build_track_a_line,
)
from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_line,
)
from potential.features.potential_pipeline.render.track_c_line import (
    build_track_c_line,
)
from potential.features.potential_pipeline.render.track_d_line import (
    build_track_d_block,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import TrackStateKind
from potential.models.track_state import (
    AnalysisSubstage,
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.coke_counter import compute_last_coke_cycle

logger = structlog.get_logger(__name__)


def _track_b_label(substage: AnalysisSubstage | None) -> str:
    """Rule 10 — dynamic Track B button label per substage."""
    if substage == "doctor_1st_waiting":
        return MainCardTemplates.btn_doctor_1st()
    if substage == "treatment":
        return MainCardTemplates.btn_treatment()
    return MainCardTemplates.btn_analyses()


def build_main_card_text(card: PotentialCardData, *, error_banner: str = "") -> str:
    """Phase S14 Rule 14 — universal header + Rule 16 A→B→C→D body."""
    coke_cycle = compute_last_coke_cycle(card.events, today=business_today())
    program_type = compute_effective_program(card.contact, card.events)
    header = build_main_card_header(
        card,
        coke_cycle=coke_cycle,
        program_type=program_type,
    )
    body = _build_card_body(card)
    return f"{header}\n\n{body}{error_banner}"


def _track_b_full_pair(state: AnalysisTrackState) -> tuple[str, str]:
    """Pick the right `full_*` for the Track B blockquote.

    For donor rejection the fold writes into `donor_full_*`; for every
    other Track B state the canonical fields are `full_ru` / `full_uz`.
    """
    if (
        state.kind == TrackStateKind.CLOSED_SUCCESS
        and state.substage == "doctor_2nd"
        and state.verdict == "rejected"
    ):
        return state.donor_full_ru, state.donor_full_uz
    return state.full_ru, state.full_uz


def _build_card_body(card: PotentialCardData) -> str:
    """Phase S14 Rule 16 — linear A→B→C→D body, no banners.

    Each slot emits its track-line followed by an expandable accordion
    when `full_*` is non-empty. Track D is None until S16 (DIF / Финал)
    introduces the 4th track-state. Empty/None entries are filtered so
    a card with only Track B active still renders cleanly.

    Line builders own their `<b>` tags + html-escape; do NOT double-escape.
    """
    track_a_block = _track_block(
        line=build_track_a_line(card.track_a),
        full_ru=card.track_a.full_ru,
        full_uz=card.track_a.full_uz,
    )
    b_full_ru, b_full_uz = _track_b_full_pair(card.track_b)
    track_b_block = _track_block(
        line=build_track_b_line(card.track_b),
        full_ru=b_full_ru,
        full_uz=b_full_uz,
    )
    track_c_block = _track_block(
        line=build_track_c_line(card.track_c),
        full_ru=card.track_c.full_ru,
        full_uz=card.track_c.full_uz,
    )
    track_d_block = build_track_d_block(card.track_d)

    blocks = [track_a_block, track_b_block, track_c_block, track_d_block]
    return "\n".join(b for b in blocks if b)


def _track_block(*, line: str, full_ru: str, full_uz: str) -> str | None:
    """Build a single track-line + optional accordion as one joined string.

    Returns None when the track has no line to render (skips the slot).
    """
    if not line:
        return None
    accordion = format_full_text_block(full_ru=full_ru, full_uz=full_uz)
    if accordion:
        return f"{line}\n{accordion}"
    return line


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


def _track_btn(text: str, action: CardAction, *, danger: bool) -> InlineKeyboardButton:
    """Track-action button — red on doctor-rejected cards, default otherwise."""
    if danger:
        from libs.telegram.colored_button import styled_button

        return styled_button(text, PotCard(action=action).pack(), style="danger")
    return _btn(text, action)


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


def _drill_btn(action: DrillAction, label: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=label,
        callback_data=CardDrillDown(action=action).pack(),
    )


def _dif_or_final_label(card: PotentialCardData) -> tuple[str, CardAction]:
    """S16b — toggle [💉 ДИФ] vs [🎉 Финал] in the keyboard."""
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


def _is_track_d_active(card: PotentialCardData) -> bool:
    td = card.track_d
    return td.dif_phase == "rescheduled" or td.flight_phase == "rescheduled"


def is_any_track_active(card: PotentialCardData) -> bool:
    return (
        _is_track_abc_active(card.track_a)
        or _is_track_abc_active(card.track_b)
        or _is_track_abc_active(card.track_c)
        or _is_track_d_active(card)
    )


def _archive_callback_buttons(
    card: PotentialCardData,
) -> tuple[InlineKeyboardButton, InlineKeyboardButton]:
    """S17a §1 — archive/callback buttons danger when any track active."""
    if is_any_track_active(card):
        from libs.telegram.colored_button import styled_button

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
    drill: Literal["main", "drill"] = "main",
) -> InlineKeyboardMarkup:
    """Phase S12 T17 — `drill="drill"` swaps in the 4-track keyboard.

    When `drill="drill"` and the card mode allows track interaction
    (NORMAL / OTHER_ACTIVE), the 4 track buttons + back button are returned
    instead of the regular keyboard. The card text stays unchanged — the
    handler only edits `reply_markup` (PM-S12-8 + PM-S12-15).
    """
    edit_btn = _edit_button(card.contact.id, webapp_url)
    rows: list[list[InlineKeyboardButton]]
    # S14 Phase 5: drill mode opens for any card EXCEPT doctor-rejected
    # (Rule 1 — track buttons are blocked there, so a slimmed drill view
    # would be misleading). IN_PROGRAM / NOT_JOINED cards are unreachable.
    track_b_label = _track_b_label(card.track_b.substage)
    dif_label, dif_action = _dif_or_final_label(card)
    if drill == "drill" and not _is_doctor_rejected(card):
        rows = [
            _row(
                _btn(MainCardTemplates.btn_period(), CardAction.PERIOD),
                _btn(track_b_label, CardAction.ANALYSES),
            ),
            _row(
                _btn(MainCardTemplates.btn_other(), CardAction.OTHER),
                _btn(dif_label, dif_action),
            ),
            _row(
                _drill_btn(DrillAction.CLOSE, MainCardTemplates.btn_drill_back()),
            ),
        ]
        rows = [r for r in rows if r]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    # Standard 9-button layout for ALL card modes (S14 Phase 5 retired the
    # four mode-specific keyboards: OTHER_ACTIVE / REJECTED / IN_PROGRAM /
    # NOT_JOINED). S14 Rule 1: doctor-rejected cards style the four
    # track-action buttons `danger`; manager finalises via the standard
    # `[↩️ В обзвон]` / `[🗑 В архив]` flow (S17).
    danger = _is_doctor_rejected(card)
    rows = [
        _row(
            _track_btn(
                MainCardTemplates.btn_period(),
                CardAction.PERIOD,
                danger=danger,
            ),
            _track_btn(
                track_b_label,
                CardAction.ANALYSES,
                danger=danger,
            ),
        ),
        _row(
            _track_btn(
                MainCardTemplates.btn_other(),
                CardAction.OTHER,
                danger=danger,
            ),
            _track_btn(
                dif_label,
                dif_action,
                danger=danger,
            ),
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
