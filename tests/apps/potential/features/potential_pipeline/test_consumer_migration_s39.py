"""Phase S39 — consumer migration test: sub_track_b_menu reads 4 new fields."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    build_sub_track_b_menu_keyboard,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState


def _card(**kw: object) -> PotentialCardData:
    defaults = {
        "contact": MagicMock(id=1, age=25, date_of_birth=None),
        "phones": [],
        "events": [],
        "period": PeriodState(),
        "coke": CokeState(),
        "track_c": OtherTrackState(),
        "track_d": DifTrackState(),
        "analyses": AnalysesState(),
        "treatment": TreatmentState(),
        "doctor_1st": Doctor1stState(),
        "doctor_2nd": Doctor2ndState(),
    }
    defaults.update(kw)
    return PotentialCardData(**defaults)  # type: ignore[arg-type]


def test_submenu_uses_new_fields_for_button_styles() -> None:
    card = _card(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 6, 1),
        ),
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 7, 1),
        ),
    )
    kb = build_sub_track_b_menu_keyboard(card)
    buttons = [b for row in kb.inline_keyboard for b in row]
    analyses_btn = next(
        b for b in buttons if "Анализы" in b.text or "Tahlillar" in b.text
    )
    assert analyses_btn.style == "success"


def test_submenu_treatment_active_shows_success() -> None:
    card = _card(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 7, 1),
        ),
    )
    kb = build_sub_track_b_menu_keyboard(card)
    buttons = [b for row in kb.inline_keyboard for b in row]
    treatment_btn = next(
        b for b in buttons if "Лечение" in b.text or "Davolash" in b.text
    )
    assert treatment_btn.style == "success"


def test_submenu_empty_stages_show_default_styles() -> None:
    """EMPTY stages → primary for analyses/doctor, danger for treatment."""
    card = _card()
    kb = build_sub_track_b_menu_keyboard(card)
    buttons = [b for row in kb.inline_keyboard for b in row]
    analyses_btn = next(
        b for b in buttons if "Анализы" in b.text or "Tahlillar" in b.text
    )
    treatment_btn = next(
        b for b in buttons if "Лечение" in b.text or "Davolash" in b.text
    )
    doctor_1st_btn = next(
        b
        for b in buttons
        if ("1" in b.text and "врач" in b.text.lower())
        or "1-shifokor" in b.text.lower()
    )
    assert analyses_btn.style == "primary"
    assert doctor_1st_btn.style == "primary"
    assert treatment_btn.style == "danger"
