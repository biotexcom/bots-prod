"""track_b_stage_view — single active-stage icon+date source (design §4.1)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_b_stage_view import (
    build_b_winner_line,
    build_treatment_active_line,
)
from apps.potential.models.analyses_state import AnalysesState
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
        "priority_group": PriorityGroup.DOCTOR_2ND,
        "sort_key": (0, 0, 0.0, 0),
    }
    base.update(boxes)
    return CandidateRow(**base)  # type: ignore[arg-type]


def test_active_doctor_2nd_uses_scheduled_date_not_donor_verdict_at() -> None:
    row = _row(
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE,
            scheduled_date=date(2026, 5, 18),
            donor_verdict_at=None,  # the trap: None until closed
        )
    )
    line = build_b_winner_line(row, date(2026, 6, 5))
    assert line is not None
    assert ActionIcon.DOCTOR_2ND.value in line.text
    assert line.sort_date == date(2026, 5, 18)


def test_active_analyses_uses_appointment_date() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 6, 10)
        )
    )
    line = build_b_winner_line(row, date(2026, 6, 5))
    assert line is not None and ActionIcon.ANALYSES.value in line.text


def test_treatment_active_line_uses_end_date_and_carries_full_text() -> None:
    t = TreatmentState(
        kind=TrackBStageKind.ACTIVE,
        treatment_end_date=date(2026, 6, 25),
        full_ru="лечение",
        full_uz="davolash",
    )
    line = build_treatment_active_line(t, date(2026, 6, 5))
    assert line is not None
    assert ActionIcon.TREATMENT.value in line.text
    assert line.full_ru == "лечение" and line.full_uz == "davolash"


def test_doctor_1st_active_line_carries_reschedule_reason() -> None:
    from apps.potential.features.potential_pipeline.render.track_b_stage_view import (
        build_doctor_1st_active_line,
    )
    from apps.potential.models.doctor_1st_state import Doctor1stState

    plain = Doctor1stState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 6, 20)
    )
    extended = Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 6, 20),
        extension_count=1,
        full_ru="Заболела",
        full_uz="Kasal bo'ldi",
    )
    today = date(2026, 6, 11)
    plain_line = build_doctor_1st_active_line(plain, today)
    assert plain_line is not None and plain_line.full_ru == ""
    line = build_doctor_1st_active_line(extended, today)
    assert line is not None
    assert line.full_ru == "Заболела" and line.full_uz == "Kasal bo'ldi"


def test_doctor_2nd_active_line_carries_reschedule_reason() -> None:
    from apps.potential.features.potential_pipeline.render.track_b_stage_view import (
        build_doctor_2nd_active_line,
    )

    plain = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 6, 20)
    )
    extended = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 6, 20),
        extension_count=1,
        full_ru="Заболела",
        full_uz="Kasal bo'ldi",
    )
    today = date(2026, 6, 11)
    plain_line = build_doctor_2nd_active_line(plain, today)
    assert plain_line is not None and plain_line.full_ru == ""
    line = build_doctor_2nd_active_line(extended, today)
    assert line is not None
    assert line.full_ru == "Заболела" and line.full_uz == "Kasal bo'ldi"
