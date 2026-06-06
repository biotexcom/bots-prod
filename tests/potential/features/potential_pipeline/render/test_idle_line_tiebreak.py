"""Bug 5 — same-day double-close: the LAST actually-closed Track-B stage wins."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.track_state import CokeState, OtherTrackState, PeriodState

TODAY = date(2026, 5, 27)
_TS = datetime(2026, 4, 1)
_CLOSE = date(2026, 5, 20)


def _row(*, analyses: AnalysesState, doctor_1st: Doctor1stState) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Test",
        pipeline_added_at=_TS,
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.IDLE,
        sort_key=(5, 0, 0.0, 1),
        analyses=analyses,
        doctor_1st=doctor_1st,
    )


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_higher_closing_id_wins_on_same_day_tie() -> None:
    # analyses closed by event 900; doctor_1st closed by event 950 — same date.
    # doctor_1st (the later close) must own the 💤 icon. The OPENING ids are
    # set OPPOSITE to the closing ids (analyses opened LATER, id 20; doctor_1st
    # opened EARLIER, id 10) so the buggy "sort by opening id" would wrongly pick
    # analyses — the test only passes once the sort uses closed_event_id.
    analyses = AnalysesState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=_CLOSE,
        appointment_event_id=20,  # opening id — must NOT decide the tie
        closed_event_id=900,
        full_ru="analyses note",
    )
    doctor_1st = Doctor1stState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSE,
        scheduled_event_id=10,  # opening id — must NOT decide the tie
        closed_event_id=950,
        verdict="rejected",
        full_ru="doctor note",
    )
    line, full = build_idle_line(_row(analyses=analyses, doctor_1st=doctor_1st), TODAY)
    assert ActionIcon.DOCTOR_1ST.value in line
    assert ActionIcon.ANALYSES.value not in line
    assert "doctor note" in full
