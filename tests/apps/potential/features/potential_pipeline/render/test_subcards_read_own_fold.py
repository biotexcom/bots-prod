"""Bug 5: Track-B stage sub-cards render from their OWN per-stage fold.

`sub_treatment` reads `card.treatment` — NOT the diverged `card.track_b`.
(fix-2 change 15: the `sub_donor_verdict` half went with its screen.) The waiting screens must show the real
date (🟡/🟠) even when `track_b` is empty, and never crash on a missing date.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from unittest.mock import MagicMock

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.render.sub_treatment import (
    build_sub_treatment_text,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import TrackBStageKind, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState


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
        "track_c": OtherTrackState(kind=TrackStateKind.EMPTY),
    }
    defaults.update(overrides)
    return PotentialCardData(**defaults)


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
