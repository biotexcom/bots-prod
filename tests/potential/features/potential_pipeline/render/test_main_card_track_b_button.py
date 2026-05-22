"""S32: Track B button on main card is fixed '🧪🥼🤒' label + new color rules."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.models.enums import City
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.analyses_state import AnalysesState
from potential.models.card_data import PotentialCardData
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(
    *,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    doctor_1st: Doctor1stState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    anketa_complete: bool = True,
) -> PotentialCardData:
    contact = Contact(
        id=1,
        name="Маша",
        city=City.TASHKENT if anketa_complete else None,
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
        age=29,
        height=158,
        weight=50,
        children_count=1,
        cesarean_count=0,
    )
    from unittest.mock import MagicMock

    return PotentialCardData(
        contact=contact,
        phones=[MagicMock()],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=track_b if track_b is not None else AnalysisTrackState(),
        track_c=track_c
        if track_c is not None
        else OtherTrackState(kind=TrackStateKind.EMPTY),
        doctor_1st=doctor_1st if doctor_1st is not None else Doctor1stState(),
        analyses=analyses if analyses is not None else AnalysesState(),
        treatment=treatment if treatment is not None else TreatmentState(),
        doctor_2nd=doctor_2nd if doctor_2nd is not None else Doctor2ndState(),
        final=None,
        mode=CardMode.NORMAL,
    )


def _track_b_btn(card: PotentialCardData) -> object:
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and "analyses_menu" in btn.callback_data:
                return btn
    raise AssertionError("Track B button not found in keyboard")


def test_track_b_button_always_fixed_label():
    for substage in (
        None,
        "appointment",
        "doctor_1st_waiting",
        "treatment",
        "donor_2nd_waiting",
    ):
        card = _mk_card(track_b=AnalysisTrackState(substage=substage))
        btn = _track_b_btn(card)
        assert btn.text == "🧪🥼🤒"


def test_track_b_button_action_is_analyses_menu():
    card = _mk_card()
    btn = _track_b_btn(card)
    assert "analyses_menu" in btn.callback_data


class TestAnketaIncompleteStyle:
    def test_analyses_button_danger_when_anketa_incomplete(self) -> None:
        card = _mk_card(anketa_complete=False)
        btn = _track_b_btn(card)
        assert btn.style == "danger"

    def test_analyses_button_not_danger_when_anketa_complete(self) -> None:
        card = _mk_card(anketa_complete=True)
        btn = _track_b_btn(card)
        assert btn.style != "danger"


class TestS32ColorRules:
    def test_green_when_any_stage_active(self) -> None:
        card = _mk_card(
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
        )
        btn = _track_b_btn(card)
        assert btn.style == "success"

    def test_blue_when_all_stages_empty(self) -> None:
        card = _mk_card()
        btn = _track_b_btn(card)
        assert btn.style == "primary"

    def test_red_when_doctor_rejected(self) -> None:
        card = _mk_card(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                substage="doctor_1st",
                doctor_1st_kind=TrackBStageKind.CLOSED_NEGATIVE,
            ),
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
        )
        btn = _track_b_btn(card)
        assert btn.style == "danger"

    def test_red_when_other_active(self) -> None:
        card = _mk_card(
            track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE),
        )
        btn = _track_b_btn(card)
        assert btn.style == "danger"

    def test_green_beats_anketa_incomplete(self) -> None:
        card = _mk_card(
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
            anketa_complete=False,
        )
        btn = _track_b_btn(card)
        assert btn.style == "success"

    def test_doctor_rejected_beats_green(self) -> None:
        card = _mk_card(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                substage="doctor_1st",
                doctor_1st_kind=TrackBStageKind.CLOSED_NEGATIVE,
            ),
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
        )
        btn = _track_b_btn(card)
        assert btn.style == "danger"
