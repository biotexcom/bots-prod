"""Test-side composition of the list-line renderers.

`format_candidate_state_lines` lived in `render/formatting.py` until fix-3
Post-work found it had NO production caller (T13/D2): the list renders through
`format_candidate_view` / `build_idle_line` directly. The drift-lock suites
(s11 / s22b) still want the one-call composition to sweep every candidate
shape, so the wrapper moved HERE — a test helper, not a prod surface.
"""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
)
from apps.potential.features.potential_pipeline.render.idle_line import build_idle_line
from apps.potential.models.enums import FilterCategory, PriorityGroup
from apps.potential.models.list_page import CandidateRow
from libs.core.timezone import business_today


def format_candidate_state_lines(
    row: CandidateRow,
    today: date | None = None,
    *,
    filter_: FilterCategory | None = None,
) -> list[str]:
    if today is None:
        today = business_today()

    group = row.priority_group

    if group == PriorityGroup.NEW:
        return ["🆕"]

    if group == PriorityGroup.IDLE:
        line, short = build_idle_line(row, today)
        result = [line]
        if short:
            result.append(short)
        return result

    view = format_candidate_view(row, today, filter_=filter_)
    if view is None:
        line, short = build_idle_line(row, today)
        result = [line]
        if short:
            result.append(short)
        return result

    return [view.main_line]
