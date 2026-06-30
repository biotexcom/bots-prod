"""Bug 5 — same-day double-close: the LAST actually-closed Track-B stage wins."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.idle_line import build_idle_line
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.models.treatment_state import TreatmentState
from libs.core.i18n import _lang_var

TODAY = date(2026, 5, 27)
_TS = datetime(2026, 4, 1)
_CLOSE = date(2026, 5, 20)

# A same-day pair: the winner is closed LATER (higher closing id) but OPENED
# earlier (lower opening id); the foil is the opposite. So the buggy "sort by the
# opening id" picks the foil — the test only passes once the idle line sorts by
# closed_event_id. (_WIN_OPEN < _FOIL_CLOSED < _WIN_CLOSED < _FOIL_OPEN.)
_WIN_CLOSED, _WIN_OPEN = 999, 1
_FOIL_CLOSED, _FOIL_OPEN = 500, 9999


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


def _row_b(
    *,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
) -> CandidateRow:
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
        analyses=analyses or AnalysesState(),
        treatment=treatment or TreatmentState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
    )


def _analyses(closed_id: int, open_id: int, note: str) -> AnalysesState:
    return AnalysesState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=_CLOSE,
        appointment_event_id=open_id,
        closed_event_id=closed_id,
        full_ru=note,
    )


def _treatment(closed_id: int, open_id: int, note: str) -> TreatmentState:
    return TreatmentState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=_CLOSE,
        scheduled_event_id=open_id,
        closed_event_id=closed_id,
        full_ru=note,
    )


def _doctor_1st(closed_id: int, open_id: int, note: str) -> Doctor1stState:
    return Doctor1stState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSE,
        scheduled_event_id=open_id,
        closed_event_id=closed_id,
        verdict="rejected",
        full_ru=note,
    )


def _doctor_2nd(closed_id: int, open_id: int, note: str) -> Doctor2ndState:
    return Doctor2ndState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSE,
        scheduled_event_id=open_id,
        closed_event_id=closed_id,
        verdict="rejected",
        donor_full_ru=note,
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


@pytest.mark.parametrize(
    ("row", "winner_icon"),
    [
        pytest.param(
            _row_b(
                analyses=_analyses(_WIN_CLOSED, _WIN_OPEN, "WINNERNOTE"),
                treatment=_treatment(_FOIL_CLOSED, _FOIL_OPEN, "LOSERNOTE"),
            ),
            ActionIcon.ANALYSES.value,
            id="analyses",
        ),
        pytest.param(
            _row_b(
                treatment=_treatment(_WIN_CLOSED, _WIN_OPEN, "WINNERNOTE"),
                analyses=_analyses(_FOIL_CLOSED, _FOIL_OPEN, "LOSERNOTE"),
            ),
            ActionIcon.TREATMENT.value,
            id="treatment",
        ),
        pytest.param(
            _row_b(
                doctor_1st=_doctor_1st(_WIN_CLOSED, _WIN_OPEN, "WINNERNOTE"),
                analyses=_analyses(_FOIL_CLOSED, _FOIL_OPEN, "LOSERNOTE"),
            ),
            ActionIcon.DOCTOR_1ST.value,
            id="doctor_1st",
        ),
        pytest.param(
            _row_b(
                doctor_2nd=_doctor_2nd(_WIN_CLOSED, _WIN_OPEN, "WINNERNOTE"),
                analyses=_analyses(_FOIL_CLOSED, _FOIL_OPEN, "LOSERNOTE"),
            ),
            ActionIcon.DOCTOR_2ND.value,
            id="doctor_2nd",
        ),
    ],
)
def test_each_track_b_stage_idle_uses_its_closing_id(
    row: CandidateRow, winner_icon: str
) -> None:
    # Every one of the 4 Track-B idle wirings must sort by closed_event_id, not the
    # opening id. The winner closed LATER (higher closing id) yet opened earlier:
    # a buggy opening-id sort would pick the foil. Pins each stage's idle line
    # individually (analyses / treatment / doctor_1st / doctor_2nd).
    line, full = build_idle_line(row, TODAY)
    assert winner_icon in line
    assert "WINNERNOTE" in full
    assert "LOSERNOTE" not in full
