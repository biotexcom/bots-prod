from __future__ import annotations

from datetime import date

from libs.common.time import business_today
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    status_circle,
)
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
)
from potential.models.track_state import DifTrackState


def build_dif_line(state: DifTrackState, today: date) -> TrackLine | None:
    if state.dif_phase is None or state.dif_date is None:
        return None
    if state.dif_phase == "rescheduled":
        circle = status_circle(state.dif_date, today)
        return TrackLine(
            sort_date=state.dif_date,
            text=f"{circle} {format_date_with_relative(ActionIcon.DIF.value, state.dif_date, today)}",
            full_ru=state.dif_full_ru,
            full_uz=state.dif_full_uz,
        )
    if state.dif_phase == "injected":
        return TrackLine(
            sort_date=state.dif_date,
            text=f"🟢 {ActionIcon.DIF.value} {format_day_month_short(state.dif_date, today=today)}",
            full_ru=state.dif_full_ru,
            full_uz=state.dif_full_uz,
        )
    if state.dif_phase == "skipped":
        return TrackLine(
            sort_date=state.dif_date,
            text=f"❌ {ActionIcon.DIF.value} {format_day_month_short(state.dif_date, today=today)}",
            full_ru=state.dif_full_ru,
            full_uz=state.dif_full_uz,
        )
    return None


def build_flight_line(state: DifTrackState, today: date) -> TrackLine | None:
    if state.flight_phase is None or state.flight_date is None:
        return None
    if state.flight_phase == "rescheduled":
        circle = status_circle(state.flight_date, today)
        return TrackLine(
            sort_date=state.flight_date,
            text=f"{circle} {format_date_with_relative(ActionIcon.FLIGHT.value, state.flight_date, today)}",
            full_ru=state.flight_full_ru,
            full_uz=state.flight_full_uz,
        )
    if state.flight_phase == "not_flown":
        return TrackLine(
            sort_date=state.flight_date,
            text=f"❌ {ActionIcon.FLIGHT.value} {format_day_month_short(state.flight_date, today=today)}",
            full_ru=state.flight_full_ru,
            full_uz=state.flight_full_uz,
        )
    if state.flight_phase == "flown":
        return TrackLine(
            sort_date=state.flight_date,
            text=f"🟢 {ActionIcon.FLIGHT.value} {format_day_month_short(state.flight_date, today=today)}",
        )
    return None


def build_track_d_lines(
    state: DifTrackState, today: date | None = None
) -> list[TrackLine]:
    if today is None:
        today = business_today()
    lines: list[TrackLine] = []
    dif = build_dif_line(state, today)
    if dif:
        lines.append(dif)
    flight = build_flight_line(state, today)
    if flight:
        lines.append(flight)
    return lines


def build_track_d_block(state: DifTrackState) -> str | None:
    from potential.features.potential_pipeline.render.full_text_block import (
        format_full_text_block,
    )

    lines = build_track_d_lines(state)
    if not lines:
        return None
    parts: list[str] = []
    for tl in lines:
        accordion = format_full_text_block(full_ru=tl.full_ru, full_uz=tl.full_uz)
        if accordion:
            parts.append(f"{tl.text}\n{accordion}")
        else:
            parts.append(tl.text)
    return "\n".join(parts)
