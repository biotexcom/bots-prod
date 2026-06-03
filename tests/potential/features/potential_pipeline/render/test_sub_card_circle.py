"""S44 Bug 4 + S51 Bug 1: sub-card track lines must include status circle."""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock

import pytest

from call_bot.models.contact import Contact
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_text,
)
from potential.features.potential_pipeline.render.sub_coke import (
    build_sub_coke_text,
)
from potential.features.potential_pipeline.render.sub_dif import (
    build_sub_dif_text,
)
from potential.features.potential_pipeline.render.sub_doctor_1st import (
    build_sub_doctor_1st_text,
)
from potential.features.potential_pipeline.render.sub_final_new import (
    build_sub_final_new_text,
)
from potential.features.potential_pipeline.render.sub_other import (
    build_sub_other_text,
)
from potential.features.potential_pipeline.render.sub_period import (
    build_sub_period_text,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    build_sub_treatment_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import TrackBStageKind, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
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


class TestSubCardCircleGreenRed:
    """S51 Bug 1: 🟢/❌ circles for repeat cycles."""

    def test_analyses_retake_shows_green(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=date(2026, 6, 1),
            analyses_kind=TrackBStageKind.ACTIVE,
            is_retake=True,
            prev_close_reason="retake",
        )
        text = build_sub_analyses_waiting_text(
            card=_card(track_b=state), state=state, now=date(2026, 5, 22)
        )
        assert "🟢" in text

    def test_treatment_after_completed_shows_green(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 6, 10),
            prev_close_reason="treatment_completed",
        )
        text = build_sub_treatment_text(
            card=_card(track_b=state), state=state, now=date(2026, 5, 22)
        )
        assert "🟢" in text

    def test_treatment_after_not_treated_shows_red_x(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 6, 10),
            prev_close_reason="not_treated",
        )
        text = build_sub_treatment_text(
            card=_card(track_b=state), state=state, now=date(2026, 5, 22)
        )
        assert "❌" in text


class TestNewSubCardCircles:
    """S51 Bug 1: circles on 5 sub-cards that previously had none."""

    def test_period_on_time(self) -> None:
        state = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1))
        text = build_sub_period_text(card=_card(), state=state, now=date(2026, 5, 22))
        assert "🟡" in text

    def test_period_overdue(self) -> None:
        state = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20))
        text = build_sub_period_text(card=_card(), state=state, now=date(2026, 5, 22))
        assert "🟠" in text

    def test_period_reopen_active_ignores_carryover(self) -> None:
        # Bug 6: a carried close reason must NOT colour an ACTIVE stage — the
        # circle is by date alone (🟡 upcoming), never the carried 🟢.
        state = PeriodState(
            kind=PeriodKind.WAITING,
            expected=date(2026, 6, 1),
            prev_close_reason="period_started",
        )
        text = build_sub_period_text(card=_card(), state=state, now=date(2026, 5, 22))
        assert "🟡" in text
        assert "🟢" not in text

    def test_coke_on_time(self) -> None:
        state = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1))
        text = build_sub_coke_text(card=_card(), state=state, now=date(2026, 5, 10))
        assert "🟡" in text

    def test_coke_reopen_green(self) -> None:
        state = CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=date(2026, 5, 1),
            prev_close_reason="coke_course_finished",
        )
        text = build_sub_coke_text(card=_card(), state=state, now=date(2026, 5, 10))
        assert "🟢" in text

    def test_other_on_time(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE, end_date=date(2026, 6, 1)
        )
        text = build_sub_other_text(
            card=_card(track_c=state), state=state, now=date(2026, 5, 22)
        )
        assert "🟡" in text

    def test_other_reopen_active_ignores_carryover(self) -> None:
        # Bug 6: carried negative reason must NOT force ❌ on an ACTIVE stage.
        state = OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 6, 1),
            prev_close_reason="other_cancelled",
        )
        text = build_sub_other_text(
            card=_card(track_c=state), state=state, now=date(2026, 5, 22)
        )
        assert "🟡" in text
        assert "❌" not in text

    def test_dif_on_time(self) -> None:
        td = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 6, 1))
        text = build_sub_dif_text(card=_card(track_d=td), now=date(2026, 5, 22))
        assert "🟡" in text

    def test_dif_reopen_active_ignores_carryover(self) -> None:
        # Bug 6: carried close reason must NOT colour an ACTIVE дИф stage.
        td = DifTrackState(
            dif_phase="rescheduled",
            dif_date=date(2026, 6, 1),
            dif_prev_close="injected",
        )
        text = build_sub_dif_text(card=_card(track_d=td), now=date(2026, 5, 22))
        assert "🟡" in text
        assert "🟢" not in text

    def test_flight_on_time(self) -> None:
        td = DifTrackState(flight_phase="rescheduled", flight_date=date(2026, 6, 1))
        text = build_sub_final_new_text(card=_card(track_d=td), now=date(2026, 5, 22))
        assert "🟡" in text

    def test_flight_reopen_active_ignores_carryover(self) -> None:
        # Bug 6: carried negative reason must NOT force ❌ on an ACTIVE flight stage.
        td = DifTrackState(
            flight_phase="rescheduled",
            flight_date=date(2026, 6, 1),
            flight_prev_close="not_flown",
        )
        text = build_sub_final_new_text(card=_card(track_d=td), now=date(2026, 5, 22))
        assert "🟡" in text
        assert "❌" not in text
