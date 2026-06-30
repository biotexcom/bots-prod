"""Single VIEW source for track-B active lines (design §4.1 / §4.4, Level 2).

«Active stage → icon + date» lives here ONCE. List + sort + idle all read this
map so the active line can never be defined twice differently.

DATE MAP (§4.1 — DO NOT swap донор fields). Icons come from ActionIcon:
  analyses   → AnalysesState.appointment_date
  doctor_1st → Doctor1stState.scheduled_date
  treatment  → TreatmentState.treatment_end_date
  doctor_2nd → Doctor2ndState.scheduled_date   (NOT donor_verdict_at!)

`warn=True` matches the list's historical behaviour (`format_date_with_relative`
default) — `format_candidate_view` keys its hidden-overdue count on the `⚠️`
marker in the main line, so the active line MUST keep emitting it.
"""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import PriorityGroup, TrackBStageKind
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.treatment_state import TreatmentState


def _active_line(
    icon: str,
    when: date,
    today: date,
    *,
    circle: str = "",
    warn: bool = True,
    full_ru: str = "",
    full_uz: str = "",
) -> TrackLine:
    body = format_date_with_relative(icon, when, today, warn=warn)
    text = f"{circle} {body}".strip()
    return TrackLine(sort_date=when, text=text, full_ru=full_ru, full_uz=full_uz)


def build_analyses_active_line(
    a: AnalysesState, today: date, *, circle: str = ""
) -> TrackLine | None:
    if a.kind == TrackBStageKind.ACTIVE and a.appointment_date is not None:
        full_ru = a.full_ru if a.extension_count > 0 else ""
        full_uz = a.full_uz if a.extension_count > 0 else ""
        return _active_line(
            ActionIcon.ANALYSES.value,
            a.appointment_date,
            today,
            circle=circle,
            full_ru=full_ru,
            full_uz=full_uz,
        )
    return None


def build_doctor_1st_active_line(
    d: Doctor1stState, today: date, *, circle: str = ""
) -> TrackLine | None:
    if d.kind == TrackBStageKind.ACTIVE and d.scheduled_date is not None:
        return _active_line(
            ActionIcon.DOCTOR_1ST.value,
            d.scheduled_date,
            today,
            circle=circle,
            full_ru=d.full_ru if d.extension_count > 0 else "",
            full_uz=d.full_uz if d.extension_count > 0 else "",
        )
    return None


def build_doctor_2nd_active_line(
    d: Doctor2ndState, today: date, *, circle: str = ""
) -> TrackLine | None:
    if d.kind == TrackBStageKind.ACTIVE and d.scheduled_date is not None:
        return _active_line(
            ActionIcon.DOCTOR_2ND.value,
            d.scheduled_date,
            today,
            circle=circle,
            full_ru=d.full_ru if d.extension_count > 0 else "",
            full_uz=d.full_uz if d.extension_count > 0 else "",
        )
    return None


def build_treatment_active_line(
    t: TreatmentState, today: date, *, circle: str = ""
) -> TrackLine | None:
    if t.kind == TrackBStageKind.ACTIVE and t.treatment_end_date is not None:
        return _active_line(
            ActionIcon.TREATMENT.value,
            t.treatment_end_date,
            today,
            circle=circle,
            full_ru=t.full_ru,
            full_uz=t.full_uz,
        )
    return None


def build_b_winner_line(row: CandidateRow, today: date) -> TrackLine | None:
    """The active line of the B stage selected by `group_for_track(row, "B")`.

    Imported lazily to avoid a priority↔view import cycle.
    """
    from apps.potential.services.track_state.priority import group_for_track

    g = group_for_track(row, "B")
    if g == PriorityGroup.DOCTOR_1ST:
        return build_doctor_1st_active_line(row.doctor_1st, today)
    if g == PriorityGroup.DOCTOR_2ND:
        return build_doctor_2nd_active_line(row.doctor_2nd, today)
    if g == PriorityGroup.ANALYSES:
        return build_analyses_active_line(row.analyses, today)
    if g == PriorityGroup.TREATMENT:
        return build_treatment_active_line(row.treatment, today)
    return None
