"""Regression: врач2 list row (design Appendix A/B) — Камola/Юлдуз/Азиза/Раъно.

Pins the «doctor2 doesn't win the row / blank row» bug: an active врач2 must
render the 🥼🥼 line (from scheduled_date), winning over a co-active treatment.
"""

from __future__ import annotations

from copy import replace
from datetime import UTC, date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
)
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.priority import compute_priority_group

TODAY = date(2026, 6, 5)


def _row(name: str, **boxes: object) -> CandidateRow:
    base = {
        "id": 1,
        "name": name,
        "pipeline_added_at": datetime(2026, 5, 1, tzinfo=UTC),
        "period": PeriodState(),
        "coke": CokeState(),
        "track_c": OtherTrackState(),
        "track_d": DifTrackState(),
        "final": None,
        "card_mode": CardMode.NORMAL,
        "priority_group": PriorityGroup.NEW,
        "sort_key": (0, 0, 0.0, 0),
    }
    base.update(boxes)
    r = CandidateRow(**base)  # type: ignore[arg-type]
    return replace(r, priority_group=compute_priority_group(r))


@pytest.mark.parametrize(
    "name,d2_date",
    [
        ("Камola", date(2026, 5, 18)),
        ("Юлдуз", date(2026, 5, 20)),
        ("Азиза", date(2026, 5, 22)),
    ],
)
def test_doctor_2nd_candidates_render_doctor_2nd_with_date(
    name: str, d2_date: date
) -> None:
    row = _row(
        name,
        doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=d2_date),
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25)
        ),
    )
    assert row.priority_group == PriorityGroup.DOCTOR_2ND
    view = format_candidate_view(row, TODAY)
    assert view is not None
    assert ActionIcon.DOCTOR_2ND.value in view.main_line


def test_rano_still_renders_doctor_2nd() -> None:
    row = _row(
        "Раъно",
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 30)
        ),
    )
    view = format_candidate_view(row, TODAY)
    assert view is not None and ActionIcon.DOCTOR_2ND.value in view.main_line
