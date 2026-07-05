"""Bug 4: all 8 sub-cards must pass program_type to build_subcard_header."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _card_with_program_type(program_type: str = "surrogate") -> PotentialCardData:
    from apps.call_bot.models.contact import Contact
    from apps.potential.models.candidate_event import CandidateEvent
    from apps.potential.models.enums import EventType

    contact = Contact.model_validate(
        {
            "id": 1,
            "name": "Тест",
            "created_at": datetime(2026, 5, 1),
            "updated_at": datetime(2026, 5, 1),
            "program_type": program_type,
        }
    )
    event = CandidateEvent(
        id=1,
        contact_id=1,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"program_type": program_type},
        created_at=datetime(2026, 5, 1),
        created_by=99,
    )
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=[event],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 5, 14),
        ),
        track_c=OtherTrackState(),
    )


