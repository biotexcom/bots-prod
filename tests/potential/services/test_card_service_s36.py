"""tests/potential/services/test_card_service_s36.py — verify 4 new fields exist."""

from datetime import UTC, datetime

from call_bot.models.contact import Contact
from potential.models.analyses_state import AnalysesState
from potential.models.card_data import PotentialCardData
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState

_NOW = datetime(2026, 5, 20, tzinfo=UTC)


def _contact(**kw):
    defaults = {
        "id": 1,
        "name": None,
        "city": None,
        "age": None,
        "height": None,
        "weight": None,
        "children_count": None,
        "cesarean_count": None,
        "blood_type": None,
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    defaults.update(kw)
    return Contact.model_validate(defaults)


def test_card_data_has_four_new_fields():
    card = PotentialCardData(
        contact=_contact(),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        analyses=AnalysesState(),
        treatment=TreatmentState(),
        doctor_1st=Doctor1stState(),
        doctor_2nd=Doctor2ndState(),
    )
    assert card.analyses.kind.value == "empty"
    assert card.treatment.kind.value == "empty"
    assert card.doctor_1st.kind.value == "empty"
    assert card.doctor_2nd.kind.value == "empty"
