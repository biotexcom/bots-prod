"""Golden snapshot for the GROUP F icon-registry sweep (design §4.4).

Pins the EXACT rendered icon strings of the four per-stage Track B line builders
plus the composite track-A/track-B button labels. The sweep moves icon literals
into the `ActionIcon` registry — output MUST stay byte-identical. Run green
BEFORE the sweep (captures pre-sweep output) and after (proves no visual drift).
"""

from datetime import date

from apps.potential.features.potential_pipeline.render.main_card import (
    _track_a_label,
    _track_b_label,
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
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState

TODAY = date(2026, 6, 5)


def test_composite_button_labels_byte_identical() -> None:
    assert _track_a_label() == "🌙💊"
    assert _track_b_label() == "🧪🥼🤒"


def test_analyses_active_line_icon() -> None:
    line = build_analyses_lines(
        AnalysesState(kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 6, 10)),
        TODAY,
    )[0]
    assert "🧪" in line.text


def test_doctor_1st_active_line_icon() -> None:
    line = build_doctor_1st_lines(
        Doctor1stState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 6, 9)),
        TreatmentState(),
        TODAY,
    )[0]
    assert "🥼" in line.text and "🥼🥼" not in line.text


def test_doctor_2nd_active_line_icon() -> None:
    line = build_doctor_2nd_lines(
        Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 18)),
        TODAY,
    )[0]
    assert "🥼🥼" in line.text


def test_treatment_active_line_icon() -> None:
    line = build_treatment_lines(
        TreatmentState(
            kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25)
        ),
        TODAY,
    )[0]
    assert "🤒" in line.text
