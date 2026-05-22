"""S44 Bug 4: sub-card track lines must include status circle (🟡/🟠)."""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock

import pytest

from call_bot.models.contact import Contact
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_text,
)
from potential.features.potential_pipeline.render.sub_doctor_1st import (
    build_sub_doctor_1st_text,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    build_sub_treatment_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import TrackBStageKind, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


def _card(**overrides: object) -> PotentialCardData:
    contact = Contact.model_validate(
        {
            "id": 1,
            "name": "Тест",
            "created_at": datetime(2026, 5, 1),
            "updated_at": datetime(2026, 5, 1),
        }
    )
    defaults: dict = {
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


class TestSubCardCircle:
    @pytest.mark.parametrize(
        ("appointment", "today", "expected_circle"),
        [
            (date(2026, 6, 1), date(2026, 5, 22), "🟡"),
            (date(2026, 5, 20), date(2026, 5, 22), "🟠"),
        ],
        ids=["future_yellow", "overdue_orange"],
    )
    def test_analyses_waiting_has_circle(
        self,
        appointment: date,
        today: date,
        expected_circle: str,
    ) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=appointment,
            analyses_kind=TrackBStageKind.ACTIVE,
        )
        text = build_sub_analyses_waiting_text(
            card=_card(track_b=state),
            state=state,
            now=today,
        )
        assert expected_circle in text

    @pytest.mark.parametrize(
        ("appointment", "today", "expected_circle"),
        [
            (date(2026, 6, 1), date(2026, 5, 22), "🟡"),
            (date(2026, 5, 20), date(2026, 5, 22), "🟠"),
        ],
        ids=["future_yellow", "overdue_orange"],
    )
    def test_doctor_1st_has_circle(
        self,
        appointment: date,
        today: date,
        expected_circle: str,
    ) -> None:
        text = build_sub_doctor_1st_text(
            card=_card(
                doctor_1st=Doctor1stState(
                    kind=TrackBStageKind.ACTIVE,
                    scheduled_date=appointment,
                ),
            ),
            now=today,
        )
        assert expected_circle in text

    @pytest.mark.parametrize(
        ("end_date", "today", "expected_circle"),
        [
            (date(2026, 6, 10), date(2026, 5, 22), "🟡"),
            (date(2026, 5, 20), date(2026, 5, 22), "🟠"),
        ],
        ids=["future_yellow", "overdue_orange"],
    )
    def test_treatment_has_circle(
        self,
        end_date: date,
        today: date,
        expected_circle: str,
    ) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_kind=TrackBStageKind.ACTIVE,
            treatment_end_date=end_date,
        )
        text = build_sub_treatment_text(
            card=_card(track_b=state),
            state=state,
            now=today,
        )
        assert expected_circle in text
