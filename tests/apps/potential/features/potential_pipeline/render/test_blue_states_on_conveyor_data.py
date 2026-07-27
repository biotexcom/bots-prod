"""F2-24: a 🔵 «waiting on someone who is not the manager» state renders in the
LIST exactly as it renders on the CARD — on CONVEYOR data (no `scheduled_date`).

Live defect 2026-07-21 (three girls): `format_candidate_view` returned None for a
girl awaiting a doctor's conclusion, so the list drew 💤 «nothing is happening
here» over the exact girls who were waiting on a doctor. The card said
`🔵 🥼 21 июл. ждём заключение 6 дн.` at the same moment.

Owner 2026-07-26: «список должен показывать точно так же, как и карточка —
единообразно… синие единственные, где ждут не менеджера».
"""

from __future__ import annotations

from copy import replace
from datetime import UTC, date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
)
from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (
    build_treatment_lines,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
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
from libs.models.contact import Contact

TODAY = date(2026, 7, 27)


def _row(**boxes: object) -> CandidateRow:
    base: dict[str, object] = {
        "id": 1,
        "name": "Зилола",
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


def _card(row: CandidateRow) -> PotentialCardData:
    """The same folded states, seen by the CARD instead of the list."""
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Зилола",
            created_at=datetime(2026, 7, 1),
            updated_at=datetime(2026, 7, 1),
        ),
        phones=[],
        events=[],
        period=row.period,
        coke=row.coke,
        track_c=row.track_c,
        track_d=row.track_d,
        analyses=row.analyses,
        doctor_1st=row.doctor_1st,
        doctor_2nd=row.doctor_2nd,
        treatment=row.treatment,
    )


# --- the live shape: awaiting a doctor's conclusion, no scheduled_date --------
_AWAITING_D1 = Doctor1stState(
    kind=TrackBStageKind.ACTIVE,
    awaiting_conclusion=True,
    sent_on=date(2026, 7, 21),
    send_id=10,
)


def test_doctor_1st_awaiting_conclusion_is_not_idle_in_the_list() -> None:
    row = _row(doctor_1st=_AWAITING_D1)
    view = format_candidate_view(row, TODAY)
    assert view is not None, "a girl waiting on a doctor must never fall to 💤"
    card_line = build_doctor_1st_lines(row.doctor_1st, row.treatment, TODAY)[0]
    assert view.main_line == card_line.text
    assert "ждём заключение" in view.main_line


def test_analyses_came_and_waiting_is_not_an_overdue_appointment() -> None:
    """She CAME to the lab: the card says «ждём результат», while the list keyed
    on `appointment_date` and drew an overdue ⚠️ — or nothing at all."""
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            came_on=date(2026, 7, 24),
            appointment_date=None,
        )
    )
    view = format_candidate_view(row, TODAY)
    assert view is not None
    card_line = build_analyses_lines(row.analyses, TODAY)[0]
    assert view.main_line == card_line.text
    assert "⚠️" not in view.main_line


_CONVEYOR_ROWS = {
    "doctor_1st": _row(doctor_1st=_AWAITING_D1),
    "doctor_2nd": _row(
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE,
            awaiting_conclusion=True,
            sent_on=date(2026, 7, 22),
            send_id=11,
        )
    ),
    "analyses": _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            came_on=date(2026, 7, 24),
            appointment_date=None,
        )
    ),
    "treatment": _row(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 8, 5),
        )
    ),
}


@pytest.mark.parametrize("group", sorted(_CONVEYOR_ROWS))
def test_every_active_b_stage_renders_the_same_line_on_both_surfaces(
    group: str,
) -> None:
    row = _CONVEYOR_ROWS[group]
    card = _card(row)
    builders = {
        "doctor_1st": lambda: build_doctor_1st_lines(
            card.doctor_1st, card.treatment, TODAY
        ),
        "doctor_2nd": lambda: build_doctor_2nd_lines(card.doctor_2nd, TODAY),
        "analyses": lambda: build_analyses_lines(card.analyses, TODAY),
        "treatment": lambda: build_treatment_lines(card.treatment, TODAY),
    }
    card_lines = [tl.text for tl in builders[group]()]
    view = format_candidate_view(row, TODAY)
    assert view is not None, f"{group}: an active stage fell to 💤 in the list"
    assert view.main_line in card_lines, (
        f"{group}: list line {view.main_line!r} is not one of the card's {card_lines!r}"
    )
