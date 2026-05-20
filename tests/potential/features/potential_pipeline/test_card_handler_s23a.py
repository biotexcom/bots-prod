from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import CardAction
from potential.features.potential_pipeline.handlers.card import (
    _blocking_popup,
    _is_action_active,
)
from potential.models.card_data import PotentialCardData
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import TrackBStageKind, TrackStateKind
from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": "Тест",
            "created_at": datetime(2026, 5, 1),
            "updated_at": datetime(2026, 5, 1),
        }
    )


def _card(
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    doctor_1st: Doctor1stState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=[],
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        doctor_1st=doctor_1st or Doctor1stState(),
    )


class TestIsActionActive:
    def test_period_active(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
        )
        assert _is_action_active(card, CardAction.PERIOD) is True

    def test_period_inactive(self) -> None:
        assert _is_action_active(_card(), CardAction.PERIOD) is False

    def test_dif_active(self) -> None:
        card = _card(
            track_d=DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 6, 1))
        )
        assert _is_action_active(card, CardAction.DIF) is True

    def test_flight_active(self) -> None:
        card = _card(
            track_d=DifTrackState(
                flight_phase="rescheduled", flight_date=date(2026, 6, 1)
            )
        )
        assert _is_action_active(card, CardAction.FLIGHT) is True

    def test_final_maps_to_flight(self) -> None:
        card = _card(
            track_d=DifTrackState(
                flight_phase="rescheduled", flight_date=date(2026, 6, 1)
            )
        )
        assert _is_action_active(card, CardAction.FINAL) is True


class TestBlockingPopup:
    def test_no_blocking_when_empty(self) -> None:
        assert _blocking_popup(_card(), CardAction.PERIOD) is None

    def test_doctor_rejected_blocks(self) -> None:
        card = _card(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE, substage="doctor_1st"
            ),
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
        )
        assert _blocking_popup(card, CardAction.PERIOD) is not None

    def test_other_active_blocks_actions(self) -> None:
        card = _card(track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE))
        popup = _blocking_popup(card, CardAction.PERIOD)
        assert popup is not None
        assert "Другое" in popup

    def test_actions_active_blocks_other(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
        )
        popup = _blocking_popup(card, CardAction.OTHER)
        assert popup is not None

    def test_max_two_blocks_third(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE),
        )
        popup = _blocking_popup(card, CardAction.DIF)
        assert popup is not None
        assert "2" in popup

    def test_max_two_allows_active_button(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE),
        )
        assert _blocking_popup(card, CardAction.PERIOD) is None

    def test_no_coke_gate_for_analyses(self) -> None:
        assert _blocking_popup(_card(), CardAction.ANALYSES) is None

    def test_no_precondition_for_dif(self) -> None:
        assert _blocking_popup(_card(), CardAction.DIF) is None

    def test_no_precondition_for_flight(self) -> None:
        assert _blocking_popup(_card(), CardAction.FLIGHT) is None
