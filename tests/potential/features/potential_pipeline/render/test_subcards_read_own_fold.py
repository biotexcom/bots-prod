"""Bug 5: Track-B stage sub-cards render from their OWN per-stage fold.

`sub_analyses_waiting` reads `card.analyses`, `sub_treatment` reads
`card.treatment`, `sub_donor_verdict` reads `card.doctor_2nd.scheduled_date`
— NOT the diverged `card.track_b`. The waiting screens must show the real
date (🟡/🟠) even when `track_b` is empty, and never crash on a missing date.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from unittest.mock import MagicMock

from call_bot.models.contact import Contact
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_text,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    build_sub_donor_verdict_text,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    build_sub_treatment_text,
)
from potential.models.analyses_state import AnalysesState
from potential.models.card_data import PotentialCardData
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import TrackBStageKind, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState


def _today() -> date:
    return date(2026, 6, 2)


def _card(**overrides: object) -> PotentialCardData:
    contact = Contact.model_validate(
        {
            "id": 1,
            "name": "Тест",
            "created_at": datetime(2026, 5, 1),
            "updated_at": datetime(2026, 5, 1),
        }
    )
    defaults: dict[str, Any] = {
        "contact": contact,
        "phones": [MagicMock()],
        "events": [],
        "period": PeriodState(),
        "coke": CokeState(),
        "track_b": AnalysisTrackState(kind=TrackStateKind.EMPTY),
        "track_c": OtherTrackState(kind=TrackStateKind.EMPTY),
    }
    defaults.update(overrides)
    return PotentialCardData(**defaults)


def test_analyses_waiting_reads_card_analyses_not_track_b() -> None:
    card = _card(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 6, 17),
            is_retake=True,
        ),
        # track_b stays default (appointment_date=None) — old code crashed here.
    )
    text = build_sub_analyses_waiting_text(card=card, now=_today())
    assert "🟡" in text  # upcoming, active_circle


def test_donor_verdict_reads_scheduled_date() -> None:
    card = _card(
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE,
            scheduled_date=date(2026, 6, 20),
        ),
    )
    text = build_sub_donor_verdict_text(card=card, now=_today())
    assert "🥼🥼" in text  # date rendered, not header-only empty screen


def test_treatment_reads_card_treatment() -> None:
    card = _card(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 6, 10),
            full_ru="лечение",
        ),
    )
    text = build_sub_treatment_text(card=card, now=_today())
    assert "🟡" in text


def test_analyses_waiting_none_date_is_graceful() -> None:
    # missing date → safe placeholder, never AssertionError/crash
    card = _card(analyses=AnalysesState(kind=TrackBStageKind.ACTIVE))
    text = build_sub_analyses_waiting_text(card=card, now=_today())
    assert text  # no exception, header rendered
