"""Phase S16b — Track D track-line block for main card.

Y-format dispatcher for DIF + Flight sub-tracks. Track D can have TWO
independent sub-track lines (DIF and Flight), each with its own accordion.
Returns the fully assembled block (lines + accordions), or None when no
Track D events exist.
"""

from __future__ import annotations

import html as _html

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from potential.features.potential_pipeline.render.weekday import format_day_month
from potential.features.potential_pipeline.templates.track_d import (
    TrackDMainLineTemplates,
)
from potential.models.track_state import DifTrackState


def _dif_short(state: DifTrackState) -> str:
    raw = state.dif_short_uz if _lang_var.get() == "uz" else state.dif_short_ru
    return _html.escape(raw or "")


def _flight_short(state: DifTrackState) -> str:
    raw = state.flight_short_uz if _lang_var.get() == "uz" else state.flight_short_ru
    return _html.escape(raw or "")


def _build_dif_line(state: DifTrackState) -> str:
    if state.dif_phase is None or state.dif_date is None:
        return ""
    day_month = format_day_month(state.dif_date)
    short = _dif_short(state)

    if state.dif_phase == "rescheduled":
        if short:
            return TrackDMainLineTemplates.dif_rescheduled_with_short(
                day_month=day_month,
                short=short,
            )
        return TrackDMainLineTemplates.dif_rescheduled(day_month=day_month)

    if state.dif_phase == "injected":
        return TrackDMainLineTemplates.dif_injected(day_month=day_month)

    if state.dif_phase == "skipped":
        return TrackDMainLineTemplates.dif_skipped(
            day_month=day_month,
            short=short or "—",
        )

    return ""


def _build_flight_line(state: DifTrackState) -> str:
    if state.flight_phase is None or state.flight_date is None:
        return ""
    day_month = format_day_month(state.flight_date)
    short = _flight_short(state)

    if state.flight_phase == "rescheduled":
        if short:
            return TrackDMainLineTemplates.flight_rescheduled_with_short(
                day_month=day_month,
                short=short,
            )
        return TrackDMainLineTemplates.flight_rescheduled(day_month=day_month)

    if state.flight_phase == "not_flown":
        return TrackDMainLineTemplates.flight_not_flown(
            day_month=day_month,
            short=short or "—",
        )

    return ""


def _sub_block(line: str, full_ru: str, full_uz: str) -> str | None:
    if not line:
        return None
    accordion = format_full_text_block(full_ru=full_ru, full_uz=full_uz)
    if accordion:
        return f"{line}\n{accordion}"
    return line


def build_track_d_block(state: DifTrackState) -> str | None:
    """Assemble the full Track D block for the main card body.

    Returns None when no Track D events exist.
    """
    parts: list[str] = []

    dif_block = _sub_block(
        _build_dif_line(state),
        state.dif_full_ru,
        state.dif_full_uz,
    )
    if dif_block:
        parts.append(dif_block)

    flight_block = _sub_block(
        _build_flight_line(state),
        state.flight_full_ru,
        state.flight_full_uz,
    )
    if flight_block:
        parts.append(flight_block)

    return "\n".join(parts) if parts else None
