"""Drift-lock: the list `↳` active line icon == the canonical priority-group
icon, and an active row's line is never empty (design §4.3).

Pins the unification invariant: list + card read the SAME per-stage winner via
`group_for_track` / `build_b_winner_line`, so the icon shown on the row can never
diverge from the group the row was sorted into, and a non-idle row always renders
a line.
"""

from copy import replace
from datetime import UTC, date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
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

# Canonical group → icon map (design §4.3). Only the B groups are asserted here;
# the other groups (FINAL/DIF/COKE/...) keep their existing dedicated tests.
_GROUP_ICON = {
    PriorityGroup.DOCTOR_2ND: ActionIcon.DOCTOR_2ND.value,
    PriorityGroup.DOCTOR_1ST: ActionIcon.DOCTOR_1ST.value,
    PriorityGroup.TREATMENT: ActionIcon.TREATMENT.value,
    PriorityGroup.ANALYSES: ActionIcon.ANALYSES.value,
}


def _row(**boxes: object) -> CandidateRow:
    base = {
        "id": 1,
        "name": "x",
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


ROWS = [
    _row(
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 18)
        )
    ),
    _row(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 6, 9)
        )
    ),
    _row(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25)
        )
    ),
    _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 6, 10)
        )
    ),
    # fix-5 F2-24: CONVEYOR-shaped rows. Every fixture above carries a
    # `scheduled_date`/`appointment_date` — the PRE-conveyor data shape — which
    # is why this lock stayed green for months while the defect was live in
    # production. These four are what the conveyor actually produces.
    _row(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.ACTIVE,
            awaiting_conclusion=True,
            sent_on=date(2026, 5, 30),
            send_id=10,
        )
    ),
    _row(
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE,
            awaiting_conclusion=True,
            sent_on=date(2026, 5, 31),
            send_id=11,
        )
    ),
    _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            came_on=date(2026, 6, 2),
            appointment_date=None,
        )
    ),
]


@pytest.mark.parametrize("row", ROWS)
def test_active_line_icon_matches_priority_group_and_is_not_empty(
    row: CandidateRow,
) -> None:
    view = format_candidate_view(row, TODAY)
    assert view is not None and view.main_line.strip()  # never empty
    expected = _GROUP_ICON[row.priority_group]
    assert expected in view.main_line
