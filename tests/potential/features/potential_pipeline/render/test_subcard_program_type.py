"""Bug 4: all 8 sub-cards must pass program_type to build_subcard_header."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _card_with_program_type(program_type: str = "surrogate") -> PotentialCardData:
    from call_bot.models.contact import Contact
    from potential.models.candidate_event import CandidateEvent
    from potential.models.enums import EventType

    contact = Contact.model_validate(
        {
            "id": 1,
            "name": "Тест",
            "created_at": datetime(2026, 5, 1),
            "updated_at": datetime(2026, 5, 1),
            "program_type": program_type,
        }
    )
    event = CandidateEvent.model_validate(
        {
            "id": 1,
            "contact_id": 1,
            "event_type": EventType.ADDED_TO_PIPELINE.value,
            "payload": {"program_type": program_type},
            "created_at": datetime(2026, 5, 1),
            "created_by": 99,
        }
    )
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=[event],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
    )


def test_sub_analyses_waiting_shows_program_type() -> None:
    card = _card_with_program_type("surrogate")
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="appointment",
        appointment_date=date(2026, 5, 14),
    )
    text = build_sub_analyses_waiting_text(
        card=card,
        state=state,
        now=date(2026, 5, 14),
    )
    assert "Сурмама" in text
