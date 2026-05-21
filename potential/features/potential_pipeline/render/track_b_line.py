from __future__ import annotations

from datetime import date

from libs.common.time import business_today
from potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    status_circle,
)
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def _analyses_done_line(appt: date, today: date) -> TrackLine:
    return TrackLine(
        sort_date=appt,
        text=f"🟢 🧪 {format_day_month_short(appt, today=today)}",
    )


def build_track_b_lines(
    state: AnalysisTrackState, today: date | None = None
) -> list[TrackLine]:
    if today is None:
        today = business_today()
    if state.kind == TrackStateKind.EMPTY:
        return []

    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.substage == "appointment" and state.appointment_date is not None:
            circle = status_circle(state.appointment_date, today)
            fmt = format_date_with_relative("🧪", state.appointment_date, today)
            return [
                TrackLine(
                    sort_date=state.appointment_date,
                    text=f"{circle} {fmt}",
                )
            ]
        if state.substage == "doctor_1st_waiting" and state.submitted_at is not None:
            lines: list[TrackLine] = []
            if state.appointment_date is not None:
                fmt = format_day_month_short(
                    state.appointment_date,
                    today=today,
                )
                lines.append(
                    TrackLine(
                        sort_date=state.appointment_date,
                        text=f"🟢 🧪 {fmt}",
                        full_ru=state.full_ru,
                        full_uz=state.full_uz,
                    )
                )
            circle = status_circle(state.submitted_at, today)
            fmt = format_date_with_relative("🥼", state.submitted_at, today, warn=False)
            lines.append(
                TrackLine(
                    sort_date=state.submitted_at,
                    text=f"{circle} {fmt}",
                )
            )
            return lines
        return []

    if (
        state.kind == TrackStateKind.TREATMENT_ACTIVE
        and state.treatment_end_date is not None
    ):
        lines = []
        if state.appointment_date is not None:
            lines.append(_analyses_done_line(state.appointment_date, today))
        circle = status_circle(state.treatment_end_date, today)
        fmt = format_date_with_relative("🤒", state.treatment_end_date, today)
        lines.append(
            TrackLine(
                sort_date=state.treatment_end_date,
                text=f"{circle} {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        )
        return lines

    if state.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        if state.substage == "donor_2nd_waiting" and state.donor_verdict_at is not None:
            lines = []
            if state.appointment_date is not None:
                lines.append(_analyses_done_line(state.appointment_date, today))
            d_fmt = format_day_month_short(state.donor_verdict_at, today=today)
            lines.append(
                TrackLine(
                    sort_date=state.donor_verdict_at,
                    text=f"🟢 🥼 {d_fmt}",
                )
            )
            circle = status_circle(state.donor_verdict_at, today)
            fmt = format_date_with_relative(
                "🥼🥼", state.donor_verdict_at, today, warn=False
            )
            lines.append(
                TrackLine(
                    sort_date=state.donor_verdict_at,
                    text=f"{circle} {fmt}",
                )
            )
            return lines
        return []

    if state.kind == TrackStateKind.CLOSED_SUCCESS:
        return _build_closed_success_lines(state, today)

    if state.kind == TrackStateKind.CLOSED_NEGATIVE:
        return _build_closed_negative_lines(state, today)

    return []


def _build_closed_success_lines(
    state: AnalysisTrackState, today: date
) -> list[TrackLine]:
    lines: list[TrackLine] = []
    if state.appointment_date is not None:
        lines.append(_analyses_done_line(state.appointment_date, today))

    if state.substage == "doctor_1st" and state.closed_at is not None:
        if state.treatment_end_date is not None:
            fmt = format_day_month_short(state.treatment_end_date, today=today)
            lines.append(
                TrackLine(sort_date=state.treatment_end_date, text=f"🟢 🤒 {fmt}")
            )
        fmt = format_day_month_short(state.closed_at, today=today)
        lines.append(TrackLine(sort_date=state.closed_at, text=f"🟢 🥼 {fmt}"))

    elif state.substage == "doctor_2nd" and state.closed_at is not None:
        if state.donor_verdict_at is not None:
            fmt = format_day_month_short(state.donor_verdict_at, today=today)
            lines.append(
                TrackLine(sort_date=state.donor_verdict_at, text=f"🟢 🥼 {fmt}")
            )
        icon = "🔴" if state.verdict == "rejected" else "🟢"
        fmt = format_day_month_short(state.closed_at, today=today)
        lines.append(
            TrackLine(
                sort_date=state.closed_at,
                text=f"{icon} 🥼🥼 {fmt}",
                full_ru=state.donor_full_ru if state.verdict == "rejected" else "",
                full_uz=state.donor_full_uz if state.verdict == "rejected" else "",
            )
        )

    return lines


def _build_closed_negative_lines(
    state: AnalysisTrackState, today: date
) -> list[TrackLine]:
    if state.substage == "appointment" and state.appointment_date is not None:
        fmt = format_day_month_short(state.appointment_date, today=today)
        return [
            TrackLine(
                sort_date=state.appointment_date,
                text=f"❌ 🧪 {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    if state.substage == "doctor_1st" and state.closed_at is not None:
        lines: list[TrackLine] = []
        if state.appointment_date is not None:
            lines.append(_analyses_done_line(state.appointment_date, today))
        fmt = format_day_month_short(state.closed_at, today=today)
        lines.append(
            TrackLine(
                sort_date=state.closed_at,
                text=f"🔴 🥼 {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        )
        return lines

    if state.substage == "treatment" and state.closed_at is not None:
        lines = []
        if state.appointment_date is not None:
            lines.append(_analyses_done_line(state.appointment_date, today))
        fmt = format_day_month_short(state.closed_at, today=today)
        lines.append(
            TrackLine(
                sort_date=state.closed_at,
                text=f"❌ 🤒 {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        )
        return lines

    return []


def build_track_b_line(state: AnalysisTrackState) -> str:
    lines = build_track_b_lines(state)
    return "\n".join(tl.text for tl in lines)
