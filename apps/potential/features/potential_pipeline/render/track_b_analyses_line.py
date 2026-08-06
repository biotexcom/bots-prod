"""Render lines for the Analyses entity (Phase S36; 1d receive §D-4.3)."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    status_circle,
)
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.enums import ReasonCode, TrackBStageKind

_ICON = ActionIcon.ANALYSES.value


def _active_line(state: AnalysesState, today: date) -> TrackLine:
    if state.came_on is not None:
        # 1d: she IS at/past the lab — never 🟠/⚠️ after came (§D-4.3).
        came_fmt = format_day_month_short(state.came_on, today=today)
        if state.came_on >= today:
            text = f"🔵 {_ICON} {came_fmt} {ReceiveTemplates.taking_analyses()}"
        else:
            waiting = ReceiveTemplates.waiting_results((today - state.came_on).days)
            text = f"🔵 {_ICON} {came_fmt} {waiting}"
        return TrackLine(
            sort_date=state.came_on,
            text=text,
            full_ru=state.full_ru,
            full_uz=state.full_uz,
        )
    assert state.appointment_date is not None  # guarded by the caller
    circle = status_circle(state.appointment_date, today)
    fmt = format_date_with_relative(_ICON, state.appointment_date, today)
    # queue №6 (owner 2026-08-05, «переносы-причины анализов пишем в экспандбл»):
    # F2-33's importance gate is REVERSED on this track — every stored reason
    # rides the expandable, so a manager never has to open История to learn why a
    # girl was moved. The `important` payload flag and `reason_is_important` are
    # untouched: История and the DOCTOR lines still honour F2-33 (the owner spoke
    # about the analyses track only). An empty reason still renders no accordion,
    # which `format_full_text_block` handles on its own.
    return TrackLine(
        sort_date=state.appointment_date,
        text=f"{circle} {fmt}",
        full_ru=state.full_ru,
        full_uz=state.full_uz,
    )


def _closed_success_accordion(state: AnalysesState) -> tuple[str, str]:
    if state.deviations:
        bullets = "\n".join(
            ReceiveTemplates.deviation_line(d) for d in state.deviations
        )
        # ф4 (C11): bold «Отклонения:» header — md_to_telegram_html renders the
        # **bold** subset at the embedding boundary (never raw <b> in full_*).
        block = f"**Отклонения:**\n{bullets}"
        return block, block
    if state.send_id is not None:
        # A lab-collected close with a clean panel (owner re-check ②: the
        # send_id kept on the closed state is exactly this arm's key).
        clean = ReceiveTemplates.no_deviations()
        return clean, clean
    # Legacy manual ANALYSIS_SUBMITTED close — read-compat full_* kept.
    return state.full_ru, state.full_uz


def build_analyses_lines(state: AnalysesState, today: date) -> list[TrackLine]:
    if state.kind == TrackBStageKind.EMPTY:
        return []

    if state.kind == TrackBStageKind.ACTIVE and (
        state.appointment_date is not None or state.came_on is not None
    ):
        return [_active_line(state, today)]

    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        d = state.closed_at or state.appointment_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        full_ru, full_uz = _closed_success_accordion(state)
        return [
            TrackLine(
                sort_date=d,
                text=f"🟢 {_ICON} {fmt}",
                full_ru=full_ru,
                full_uz=full_uz,
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_NEGATIVE:
        d = state.appointment_date or state.closed_at
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        if state.closed_reason_code == ReasonCode.LAB_NO_SHOW.value:
            # The lab's bare-fact auto-close (§D-4.3): 🔴 until the manager's
            # reasoned close turns it the standard ❌.
            fact = ReceiveTemplates.lab_no_show_fact()
            return [
                TrackLine(
                    sort_date=d,
                    text=f"🔴 {_ICON} {fmt}",
                    full_ru=fact,
                    full_uz=fact,
                )
            ]
        return [
            TrackLine(
                sort_date=d,
                text=f"❌ {_ICON} {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    return []
