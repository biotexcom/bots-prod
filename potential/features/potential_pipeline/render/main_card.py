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
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)

logger = structlog.get_logger(__name__)


def _track_a_label() -> str:
    return "🌙💊"


def _track_b_label() -> str:
    return "🧪🥼🤒"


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
    parts: list[str] = []
    for tl in all_lines:
        accordion = format_full_text_block(full_ru=tl.full_ru, full_uz=tl.full_uz)
        if accordion:
            parts.append(f"{tl.text}\n{accordion}")
        else:
            parts.append(tl.text)
    return "\n".join(parts)


def _btn(text: str, action: CardAction) -> InlineKeyboardButton:
    return styled_button(text, PotCard(action=action).pack(), style="primary")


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
        style="primary",
    )


def _row(*buttons: InlineKeyboardButton | None) -> list[InlineKeyboardButton]:
    """Drop None buttons so the keyboard stays valid when webapp_url is unset."""
    return [b for b in buttons if b is not None]


_CLOSED_KINDS = frozenset(
    {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}
)


_INACTIVE_KINDS = _CLOSED_KINDS | {TrackStateKind.EMPTY}
_REQUIRED_ANKETA_FIELDS: tuple[str, ...] = (
    "age",
    "height",
    "weight",
    "children_count",
    "cesarean_count",
    "name",
    "city",
)


def get_missing_anketa_fields(
    contact: object,
    *,
    has_phones: bool,
) -> list[str]:
    """S32: return list of missing required fields (8-field validation)."""
    missing: list[str] = []
    if not has_phones:
        missing.append("phone")
    for field in _REQUIRED_ANKETA_FIELDS:
        if getattr(contact, field, None) is None:
            missing.append(field)
    return missing


def _is_track_a_active(track_a: PeriodTrackState) -> bool:
    return (
        track_a.period_kind == PeriodKind.WAITING
        or track_a.coke_kind == CokeKind.ACTIVE
    )


def _is_track_bc_active(
    track: AnalysisTrackState | OtherTrackState,
) -> bool:
    return track.kind not in _INACTIVE_KINDS


def is_track_d_active(card: PotentialCardData) -> bool:
    td = card.track_d
    return td.dif_phase == "rescheduled" or td.flight_phase == "rescheduled"


def count_active_actions(card: PotentialCardData) -> int:
    """Count active actions among the 4 action tracks (A, B, DIF, Flight).

    Track C (OTHER) is exclusive and does NOT count toward the max-2 limit.
    S31: period and coke count independently.
    """
    count = 0
    if card.track_a.period_kind == PeriodKind.WAITING:
        count += 1
    if card.track_a.coke_kind == CokeKind.ACTIVE:
        count += 1
    if _is_track_bc_active(card.track_b):
        count += 1
    if card.track_d.dif_phase == "rescheduled":
        count += 1
    if card.track_d.flight_phase == "rescheduled":
        count += 1
    return count


def _action_btn_style(
    card: PotentialCardData,
    *,
    is_active: bool,
    active_count: int,
) -> ButtonStyle:
    if _is_doctor_rejected(card):
        return "danger"
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "danger"
    if is_active:
        return "success"
    if active_count >= 2:
        return "danger"
    return "primary"


def _compute_other_style(
    card: PotentialCardData,
    active_count: int,
) -> ButtonStyle:
    if _is_doctor_rejected(card):
        return "danger"
    if active_count > 0:
        return "danger"
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "success"
    return "primary"


def _is_track_b_any_stage_active(track_b: AnalysisTrackState) -> bool:
    if any(
        k == TrackBStageKind.ACTIVE
        for k in (
            track_b.analyses_kind,
            track_b.doctor_1st_kind,
            track_b.treatment_kind,
            track_b.doctor_2nd_kind,
        )
    ):
        return True
    return track_b.kind not in _INACTIVE_KINDS


def compute_track_b_btn_style(
    *,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    is_doctor_rejected: bool,
    anketa_incomplete: bool,
) -> ButtonStyle:
    """S32 color rules: rejected > other_active > own_active > anketa > blue."""
    if is_doctor_rejected:
        return "danger"
    if track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "danger"
    if _is_track_b_any_stage_active(track_b):
        return "success"
    if anketa_incomplete:
        return "danger"
    return "primary"


def is_any_track_active(card: PotentialCardData) -> bool:
    return (
        _is_track_a_active(card.track_a)
        or _is_track_b_any_stage_active(card.track_b)
        or _is_track_bc_active(card.track_c)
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
    mode = card.mode
    edit_btn = _edit_button(card.contact.id, webapp_url)
    back_btn = _btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)

    if mode == CardMode.IN_PROGRAM:
        return InlineKeyboardMarkup(
            inline_keyboard=[_row(edit_btn, back_btn)],
        )

    return_btn, archive_btn = _archive_callback_buttons(card)

    active_count = count_active_actions(card)
    track_a_label = _track_a_label()
    track_b_label = _track_b_label()

    style_a = _action_btn_style(
        card,
        is_active=_is_track_a_active(card.track_a),
        active_count=active_count,
    )
    anketa_incomplete = bool(
        get_missing_anketa_fields(card.contact, has_phones=bool(card.phones))
    )
    style_b = compute_track_b_btn_style(
        track_b=card.track_b,
        track_c=card.track_c,
        is_doctor_rejected=_is_doctor_rejected(card),
        anketa_incomplete=anketa_incomplete,
    )
    style_c = _compute_other_style(card, active_count)
    style_dif = _action_btn_style(
        card,
        is_active=card.track_d.dif_phase == "rescheduled",
        active_count=active_count,
    )
    style_flight = _action_btn_style(
        card,
        is_active=card.track_d.flight_phase == "rescheduled",
        active_count=active_count,
    )

    rows: list[list[InlineKeyboardButton]] = [
        _row(
            _styled_track_btn(track_a_label, CardAction.PERIOD_MENU, style_a),
            _styled_track_btn(track_b_label, CardAction.ANALYSES_MENU, style_b),
        ),
        _row(
            _styled_track_btn(MainCardTemplates.btn_other(), CardAction.OTHER, style_c),
            _styled_track_btn(MainCardTemplates.btn_dif(), CardAction.DIF, style_dif),
        ),
        _row(
            _styled_track_btn(
                MainCardTemplates.btn_final(), CardAction.FLIGHT, style_flight
            ),
            edit_btn,
        ),
        _row(return_btn, archive_btn),
        [back_btn],
    ]
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])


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
