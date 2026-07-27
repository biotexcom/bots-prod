"""Main card renderer -- text + keyboard per mode + fire-and-forget."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from apps.potential.features.potential_pipeline.callbacks import (
    AGE_STOP_BLOCKED_ACTIONS,
    STOP_BLOCKED_ACTIONS,
    CardAction,
    PotCard,
)
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.header import (
    build_main_card_header,
)
from apps.potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import (
    CardMode,
    ReasonCode,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import OtherTrackState
from apps.potential.services.program_age_block import conduit_gates_for_card
from libs.core.timezone import business_today
from libs.telegram.colored_button import ButtonStyle, styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def _track_a_label() -> str:
    return ActionIcon.PERIOD.value + ActionIcon.COKE.value


def _track_b_label(unseen: int = 0) -> str:
    label = (
        ActionIcon.ANALYSES.value
        + ActionIcon.DOCTOR_1ST.value
        + ActionIcon.TREATMENT.value
    )
    # 1d §D-4.8: unread lab messages ride the track-B button.
    return f"{label} 💬{unseen}" if unseen > 0 else label


def build_main_card_text(card: PotentialCardData) -> str:
    program_type = compute_effective_program(card.contact, card.events)
    header = build_main_card_header(
        card,
        program_type=program_type,
    )
    body = _build_card_body(card)
    blk = card.age_block
    if blk is not None and blk.soft_age_warning and blk.age is not None:
        # fix-3 §4.5B: anketa-only >40 renders NORMAL with a warning line.
        warning = MainCardTemplates.line_anketa_age_unconfirmed(blk.age)
        return f"{header}\n{warning}\n\n{body}"
    return f"{header}\n\n{body}"


def _build_card_body(card: PotentialCardData, *, today: date | None = None) -> str:
    if today is None:
        today = business_today()
    from apps.potential.features.potential_pipeline.render.track_line import (
        build_all_track_lines,
    )

    all_lines = build_all_track_lines(card, today)
    parts: list[str] = []
    for tl in all_lines:
        accordion = format_full_text_block(full_ru=tl.full_ru, full_uz=tl.full_uz)
        if accordion:
            parts.append(f"{tl.text}\n{accordion}")
        else:
            parts.append(tl.text)
    pending = build_pending_identity_part(card)
    if pending:
        parts.append(pending)
    return "\n".join(parts)


def build_pending_identity_part(card: PotentialCardData) -> str:
    """1d §D-4.3: the ⚠️ «жду ответа: та же ли девушка» line + accordion —
    shown on the card body AND the track-B submenu (NOT the list)."""
    if card.pending_identity is None:
        return ""
    full = ReceiveTemplates.pending_identity_full(
        card.pending_identity.other_contact_id
    )
    accordion = format_full_text_block(full_ru=full, full_uz=full)
    return f"{ReceiveTemplates.pending_identity_line()}\n{accordion}"


def _btn(text: str, action: CardAction) -> InlineKeyboardButton:
    return styled_button(text, PotCard(action=action).pack(), style="primary")


def _is_doctor_rejected(card: PotentialCardData) -> bool:
    # ф6 §4.4-4: the stop truth is now ConduitGates.full_stop — a d1 reject that
    # a donor-try is running/won no longer stops the card (was: bare CLOSED_NEGATIVE).
    return conduit_gates_for_card(card).full_stop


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


def _is_track_a_active(card: PotentialCardData) -> bool:
    return card.period.kind == PeriodKind.WAITING or card.coke.kind == CokeKind.ACTIVE


def _is_track_bc_active(track: OtherTrackState) -> bool:
    return track.kind not in _INACTIVE_KINDS


def is_track_d_active(card: PotentialCardData) -> bool:
    td = card.track_d
    return td.dif_phase == "rescheduled" or td.flight_phase == "rescheduled"


def count_active_actions(card: PotentialCardData) -> int:
    """Count active actions among the 5 tracks (period, coke, analyses, DIF, flight).

    Track C (OTHER) is exclusive — counted separately via mutual-exclusion popups.
    """
    count = 0
    if card.period.kind == PeriodKind.WAITING:
        count += 1
    if card.coke.kind == CokeKind.ACTIVE:
        count += 1
    if _is_track_b_any_stage_active(card):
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
) -> ButtonStyle:
    # fix-5 F2-65: no `_is_doctor_rejected → danger` arm here. A stopped card
    # renders through `_build_stop_grid`, whose paint derives from the door's own
    # blocked set (norm 5) — so this helper is never reached in a stopped state
    # and a red arm here would be dead code, not a second opinion.
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "danger"
    if is_active:
        return "success"
    return "primary"


def _compute_other_style(
    card: PotentialCardData,
    active_count: int,
) -> ButtonStyle:
    # fix-5 F2-65: no full-stop arm — see `_action_btn_style`.
    if active_count > 0:
        return "danger"
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "success"
    return "primary"


def analyses_owes_reason(analyses: AnalysesState) -> bool:
    """F2-43: the lab's bare-fact auto-close is NOT the end of the action —
    the manager still owes the no-show reason, so the buttons stay green.

    The ONE predicate both analysis-button sites read (norm 2): the main card's
    track-B button and the medicine menu's analyses stage button. (Icons named in
    words on purpose — `test_no_hardcoded_action_icons` greps prose too.)"""
    return (
        analyses.kind is TrackBStageKind.CLOSED_NEGATIVE
        and analyses.closed_reason_code == ReasonCode.LAB_NO_SHOW.value
    )


def _is_track_b_any_stage_active(card: PotentialCardData) -> bool:
    return TrackBStageKind.ACTIVE in (
        card.analyses.kind,
        card.doctor_1st.kind,
        card.treatment.kind,
        card.doctor_2nd.kind,
    )


def compute_track_b_btn_style(
    *,
    card: PotentialCardData,
    track_c: OtherTrackState,
    anketa_incomplete: bool,
) -> ButtonStyle:
    """S32 color rules: other_active > own_active > anketa > blue.

    fix-5 F2-65: no `rejected → danger` rule here — a full-stop card is painted
    by `_build_stop_grid` from the door's blocked set, so this helper only ever
    sees a LIVE girl."""
    if track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return "danger"
    # F2-43: an unreasoned lab no-show still OWES the manager an action.
    if _is_track_b_any_stage_active(card) or analyses_owes_reason(card.analyses):
        return "success"
    if anketa_incomplete:
        return "danger"
    return "primary"


def is_any_track_active(card: PotentialCardData) -> bool:
    return (
        _is_track_a_active(card)
        or _is_track_b_any_stage_active(card)
        or _is_track_bc_active(card.track_c)
        or is_track_d_active(card)
    )


def _archive_callback_buttons(
    card: PotentialCardData,
) -> tuple[InlineKeyboardButton, InlineKeyboardButton]:
    """S17a §1 — return AND archive danger while tracks are active, else both
    primary.

    fix-5 F2-65: no full-stop arm — a stopped card never reaches here (
    `_build_stop_grid` returns first, painting from the door's blocked set)."""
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


def _build_stop_grid(
    card: PotentialCardData,
    *,
    edit_btn: InlineKeyboardButton | None,
    back_btn: InlineKeyboardButton,
    blocked: frozenset[CardAction],
) -> InlineKeyboardMarkup:
    """The FULL button grid of a stopped card — closed actions red, three live.

    Shared by both stop doors (age and full stop, fix-5 F2-65 §1): the card never
    loses a button, so a manager always sees the same shape and learns WHY from
    the toast. `blocked` is the door's own set, so paint and press guard read the
    same source (norm 5) — return=danger / archive=primary follow from membership
    (fix-3 §4.5C: Архив is the one intended exit; do NOT call
    `_archive_callback_buttons` here, its active-tracks branch would paint both).
    """

    def _stop_style(action: CardAction) -> ButtonStyle:
        return "danger" if action in blocked else "primary"

    return_stop = styled_button(
        MainCardTemplates.btn_return_to_queue(),
        PotCard(action=CardAction.RETURN_TO_QUEUE).pack(),
        style=_stop_style(CardAction.RETURN_TO_QUEUE),
    )
    archive_stop = _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE)
    rows_stop: list[list[InlineKeyboardButton]] = [
        _row(
            _styled_track_btn(
                _track_a_label(),
                CardAction.PERIOD_MENU,
                _stop_style(CardAction.PERIOD_MENU),
            ),
            _styled_track_btn(
                _track_b_label(card.unseen_lab_msgs + card.unseen_doctor_msgs),
                CardAction.ANALYSES_MENU,
                _stop_style(CardAction.ANALYSES_MENU),
            ),
        ),
        _row(
            _styled_track_btn(
                MainCardTemplates.btn_other(),
                CardAction.OTHER,
                _stop_style(CardAction.OTHER),
            ),
            _styled_track_btn(
                MainCardTemplates.btn_dif(),
                CardAction.DIF,
                _stop_style(CardAction.DIF),
            ),
        ),
        _row(
            _styled_track_btn(
                MainCardTemplates.btn_final(),
                CardAction.FLIGHT,
                _stop_style(CardAction.FLIGHT),
            ),
            edit_btn,
        ),
        _row(return_stop, archive_stop),
        _row(
            back_btn,
            _styled_track_btn(
                MainCardTemplates.btn_transfer(),
                CardAction.TRANSFER,
                _stop_style(CardAction.TRANSFER),
            ),
        ),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows_stop if r])


def build_main_card_keyboard(
    card: PotentialCardData,
    *,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    mode = card.mode
    edit_btn = _edit_button(card.contact.id, webapp_url)
    back_btn = _btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)

    if mode == CardMode.IN_PROGRAM:
        transfer_btn = _btn(
            MainCardTemplates.btn_transfer(),
            CardAction.TRANSFER,
        )
        return InlineKeyboardMarkup(
            inline_keyboard=[
                _row(edit_btn),
                _row(back_btn, transfer_btn),
            ],
        )

    if mode == CardMode.AGE_STOP:
        return _build_stop_grid(
            card,
            edit_btn=edit_btn,
            back_btn=back_btn,
            blocked=AGE_STOP_BLOCKED_ACTIONS,
        )

    # ф6 §4.4-5: ONE gate computed once — the full-stop branch and the DIF /
    # flight paints below both read it.
    gates = conduit_gates_for_card(card)
    if gates.full_stop:
        # fix-5 F2-65 §1 (owner ANNULLED f9 §4.8's three-button collapse
        # 2026-07-23): a stopped card looks NORMAL — the whole grid is there,
        # closed actions are RED and their press pops a human toast. Both stops
        # now render the same layout; only the door set differs.
        return _build_stop_grid(
            card,
            edit_btn=edit_btn,
            back_btn=back_btn,
            blocked=STOP_BLOCKED_ACTIONS,
        )

    return_btn, archive_btn = _archive_callback_buttons(card)

    active_count = count_active_actions(card)
    track_a_label = _track_a_label()
    track_b_label = _track_b_label(card.unseen_lab_msgs + card.unseen_doctor_msgs)

    style_a = _action_btn_style(card, is_active=_is_track_a_active(card))
    anketa_incomplete = bool(
        get_missing_anketa_fields(card.contact, has_phones=bool(card.phones))
    )
    style_b = compute_track_b_btn_style(
        card=card,
        track_c=card.track_c,
        anketa_incomplete=anketa_incomplete,
    )
    style_c = _compute_other_style(card, active_count)
    dif_active = card.track_d.dif_phase == "rescheduled"
    style_dif = _action_btn_style(card, is_active=dif_active)
    if gates.dif_cause is not None and not dif_active:
        # red by program OR by verdict cause; an in-flight DIF keeps its success
        # so the manager can still manage it (fix-3 §4.5D exemption preserved).
        style_dif = "danger"
    flight_active = card.track_d.flight_phase == "rescheduled"
    style_flight = _action_btn_style(card, is_active=flight_active)
    if gates.flight_cause is not None and not flight_active:
        style_flight = "danger"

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
        _row(
            back_btn,
            _btn(MainCardTemplates.btn_transfer(), CardAction.TRANSFER),
        ),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])


async def render_main_card(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
    webapp_url: str = "",
) -> None:
    """Phase S12 §1 — render with `parse_mode=HTML` for `<blockquote>` support."""
    text = build_main_card_text(card)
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
) -> None:
    task = asyncio.create_task(
        render_main_card(
            bot,
            telegram_id,
            card,
            msg_id=msg_id,
            webapp_url=webapp_url,
        ),
        name=f"pot-card-render-{telegram_id}-{card.contact.id}",
    )
    _pending_card_renders.add(task)
    task.add_done_callback(_on_card_render_done)


async def drain_pending_card_renders() -> None:
    if _pending_card_renders:
        await asyncio.gather(*_pending_card_renders, return_exceptions=True)
