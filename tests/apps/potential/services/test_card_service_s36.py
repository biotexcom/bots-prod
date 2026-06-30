"""tests/potential/services/test_card_service_s36.py — verify 4 new fields exist."""

from datetime import UTC, datetime

from apps.call_bot.models.contact import Contact
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState

_NOW = datetime(2026, 5, 20, tzinfo=UTC)


def _contact(**kw: object) -> Contact:
    defaults: dict[str, object] = {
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


def test_card_data_has_four_new_fields() -> None:
    card = PotentialCardData(
        contact=_contact(),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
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
