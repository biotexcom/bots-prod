"""tests/potential/models/test_treatment_state.py"""

from __future__ import annotations

from datetime import date

from potential.models.enums import TrackBStageKind
from potential.models.treatment_state import TreatmentState


def test_default_empty():
    s = TreatmentState()
    assert s.kind == TrackBStageKind.EMPTY
    assert s.treatment_end_date is None
    assert s.extension_count == 0
    assert s.short_ru == ""
    assert s.full_ru == ""


def test_frozen():
    s = TreatmentState()
    try:
        s.kind = TrackBStageKind.ACTIVE  # type: ignore[misc]
        raise AssertionError("should be frozen")
    except AttributeError:
        pass


def test_active_with_description():
    s = TreatmentState(
        kind=TrackBStageKind.ACTIVE,
        treatment_end_date=date(2026, 6, 24),
        short_ru="Антибиотики",
        short_uz="Antibiotiklar",
        full_ru="Антибиотики 2 недели от инфекции",
        full_uz="Infektsiyaga qarshi 2 hafta antibiotiklar",
    )
    assert s.treatment_end_date == date(2026, 6, 24)
    assert s.short_ru == "Антибиотики"
