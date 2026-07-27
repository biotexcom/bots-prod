"""F2-41 drift-lock: for every track-B state, LIST line == CARD line.

Owner 2026-07-22: «правило одно для всех всегда» — an INVARIANT, not a case list,
so this walks a matrix of states instead of naming scenarios.

It is green by CONSTRUCTION since fix-5 T9: the list's four private line builders
were deleted and `build_b_winner_line` delegates to the card builders. The lock
exists so the split cannot come back — re-introducing a list-only rule reds it on
the first state that disagrees, including the accordion text (F2-41's own
example: the lab «не пришла» fact showed on the card and nowhere in the list).
"""

from __future__ import annotations

from copy import replace
from datetime import UTC, date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_stage_view import (
    build_b_winner_line,
)
from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (
    build_treatment_lines,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    ReasonCode,
    TrackBStageKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.priority import compute_priority_group

TODAY = date(2026, 7, 27)
_ACT = TrackBStageKind.ACTIVE
_NEG = TrackBStageKind.CLOSED_NEGATIVE
_POS = TrackBStageKind.CLOSED_SUCCESS


def _row(**boxes: object) -> CandidateRow:
    base: dict[str, object] = {
        "id": 1,
        "name": "x",
        "pipeline_added_at": datetime(2026, 7, 1, tzinfo=UTC),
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


def _matrix() -> list[tuple[str, CandidateRow]]:
    """One row per track-B state the folds can produce — both the pre-conveyor
    shapes (dated appointments) and the conveyor ones (waiting, no date)."""
    return [
        (
            "analyses_appointed",
            _row(analyses=AnalysesState(kind=_ACT, appointment_date=date(2026, 7, 30))),
        ),
        (
            "analyses_came",
            _row(analyses=AnalysesState(kind=_ACT, came_on=date(2026, 7, 24))),
        ),
        (
            "analyses_lab_no_show",
            _row(
                analyses=AnalysesState(
                    kind=_NEG,
                    closed_reason_code=ReasonCode.LAB_NO_SHOW.value,
                    closed_at=date(2026, 7, 22),
                )
            ),
        ),
        (
            "analyses_submitted",
            _row(
                analyses=AnalysesState(
                    kind=_POS,
                    submitted_at=date(2026, 7, 23),
                    closed_at=date(2026, 7, 23),
                )
            ),
        ),
        (
            "doctor_1st_scheduled",
            _row(
                doctor_1st=Doctor1stState(kind=_ACT, scheduled_date=date(2026, 7, 29))
            ),
        ),
        (
            "doctor_1st_awaiting",
            _row(
                doctor_1st=Doctor1stState(
                    kind=_ACT,
                    awaiting_conclusion=True,
                    sent_on=date(2026, 7, 21),
                    send_id=10,
                )
            ),
        ),
        (
            "doctor_2nd_scheduled",
            _row(
                doctor_2nd=Doctor2ndState(kind=_ACT, scheduled_date=date(2026, 7, 28))
            ),
        ),
        (
            "doctor_2nd_awaiting",
            _row(
                doctor_2nd=Doctor2ndState(
                    kind=_ACT,
                    awaiting_conclusion=True,
                    sent_on=date(2026, 7, 22),
                    send_id=11,
                )
            ),
        ),
        (
            "treatment_active",
            _row(
                treatment=TreatmentState(kind=_ACT, treatment_end_date=date(2026, 8, 5))
            ),
        ),
    ]


def _card_lines(row: CandidateRow) -> list[tuple[str, str, str]]:
    """Every line the CARD would draw for this row's track-B boxes."""
    lines = [
        *build_analyses_lines(row.analyses, TODAY),
        *build_doctor_1st_lines(row.doctor_1st, row.treatment, TODAY, row.verdict_plan),
        *build_doctor_2nd_lines(row.doctor_2nd, TODAY, row.verdict_plan),
        *build_treatment_lines(row.treatment, TODAY),
    ]
    return [(tl.text, tl.full_ru, tl.full_uz) for tl in lines]


@pytest.mark.parametrize(
    ("name", "row"), _matrix(), ids=lambda v: v if isinstance(v, str) else ""
)
def test_list_line_and_its_accordion_come_from_the_card(
    name: str, row: CandidateRow
) -> None:
    winner = build_b_winner_line(row, TODAY)
    if winner is None:
        pytest.skip(f"{name}: no track-B winner (covered by the idle-line tests)")
    assert (winner.text, winner.full_ru, winner.full_uz) in _card_lines(row), (
        f"{name}: the list drew a line the card never would — a list-only "
        f"rendering rule is back"
    )
