"""Bug 6: ACTIVE stage sub-cards colour the circle by date alone (🟡/🟠).

A carried `prev_close_reason` from a prior cycle must NOT force 🟢/❌ on an
ongoing stage — that was the masking bug. Covers the 4 sub-cards migrated in
Task 2 (sub_period / sub_other / sub_dif / sub_final_new).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from unittest.mock import MagicMock

from call_bot.models.contact import Contact
from potential.features.potential_pipeline.render.sub_dif import build_sub_dif_text
from potential.features.potential_pipeline.render.sub_final_new import (
    build_sub_final_new_text,
)
from potential.features.potential_pipeline.render.sub_other import build_sub_other_text
from potential.features.potential_pipeline.render.sub_period import (
    build_sub_period_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)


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
        "coke": CokeState(kind=CokeKind.EMPTY),
        "track_b": AnalysisTrackState(kind=TrackStateKind.EMPTY),
        "track_c": OtherTrackState(kind=TrackStateKind.EMPTY),
    }
    defaults.update(overrides)
    return PotentialCardData(**defaults)


def test_active_period_upcoming_with_carried_success_is_yellow() -> None:
    state = PeriodState(
        kind=PeriodKind.WAITING,
        expected=date(2026, 6, 10),
        prev_close_reason="period_started",
    )
    text = build_sub_period_text(card=_card(), state=state, now=_today())
    assert "🟡" in text
    assert "🟢" not in text


def test_active_other_overdue_with_carried_negative_is_orange() -> None:
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=date(2026, 5, 30),
        prev_close_reason="other_cancelled",
    )
    text = build_sub_other_text(card=_card(track_c=state), state=state, now=_today())
    assert "🟠" in text
    assert "❌" not in text


def test_active_dif_upcoming_with_carried_success_is_yellow() -> None:
    td = DifTrackState(
        dif_phase="rescheduled",
        dif_date=date(2026, 6, 10),
        dif_prev_close="injected",
    )
    text = build_sub_dif_text(card=_card(track_d=td), now=_today())
    assert "🟡" in text
    assert "🟢" not in text


def test_active_flight_overdue_with_carried_negative_is_orange() -> None:
    td = DifTrackState(
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 30),
        flight_prev_close="not_flown",
    )
    text = build_sub_final_new_text(card=_card(track_d=td), now=_today())
    assert "🟠" in text
    assert "❌" not in text
