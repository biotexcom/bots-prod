"""S32: Track B button on main card is fixed '🧪🥼🤒' label + new color rules."""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, date, datetime

import pytest
from aiogram.types import InlineKeyboardButton

from apps.call_bot.models.contact import Contact
from apps.call_bot.models.enums import City
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    EventType,
    ReasonCode,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(
    *,
    track_c: OtherTrackState | None = None,
    doctor_1st: Doctor1stState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    anketa_complete: bool = True,
    events: list[CandidateEvent] | None = None,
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
        events=events or [],
        period=PeriodState(),
        coke=CokeState(),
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


def _donor_try_events() -> list[CandidateEvent]:
    """A d1 reject followed by the doctor's donor switch — the donor try lifts
    the full stop (§4.4-4), so the full keyboard still renders."""
    return [
        CandidateEvent(
            id=1,
            contact_id=1,
            event_type=EventType.DOCTOR_VERDICT,
            payload={"duty": "surrogate_verdict", "kind": "rejected"},
            created_at=datetime(2026, 4, 1, tzinfo=UTC),
            created_by=None,
        ),
        CandidateEvent(
            id=2,
            contact_id=1,
            event_type=EventType.PROGRAM_SWITCHED,
            payload={"program": "donor", "decided_by": "doctor"},
            created_at=datetime(2026, 4, 2, tzinfo=UTC),
            created_by=None,
        ),
    ]


def _track_b_btn(card: PotentialCardData) -> InlineKeyboardButton:
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and "analyses_menu" in btn.callback_data:
                return btn
    raise AssertionError("Track B button not found in keyboard")


def test_track_b_button_always_fixed_label() -> None:
    # The Track B button label is fixed regardless of which stage is active.
    _active = TrackBStageKind.ACTIVE
    cards = [
        _mk_card(),
        _mk_card(analyses=AnalysesState(kind=_active)),
        _mk_card(doctor_1st=Doctor1stState(kind=_active)),
        _mk_card(treatment=TreatmentState(kind=_active)),
        _mk_card(doctor_2nd=Doctor2ndState(kind=_active)),
    ]
    for card in cards:
        btn = _track_b_btn(card)
        assert btn.text == "🧪🥼🤒"


def test_track_b_button_action_is_analyses_menu() -> None:
    card = _mk_card()
    btn = _track_b_btn(card)
    assert "analyses_menu" in (btn.callback_data or "")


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

    def test_lab_no_show_keeps_the_button_green(self) -> None:
        """F2-43: the lab's «не пришла» is a bare FACT, not the end of the action
        — the manager still owes the reason, so the button stays GREEN until he
        closes it himself."""
        card = _mk_card(
            analyses=AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_reason_code=ReasonCode.LAB_NO_SHOW.value,
                closed_at=date(2026, 7, 22),
            ),
        )
        assert _track_b_btn(card).style == "success"

    def test_manager_reasoned_close_turns_the_button_blue(self) -> None:
        """…and once he HAS closed it with a reason, the action is really over."""
        card = _mk_card(
            analyses=AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_reason_code=ReasonCode.NO_SHOW.value,
                closed_at=date(2026, 7, 22),
            ),
        )
        assert _track_b_btn(card).style == "primary"

    def test_doctor_rejected_card_keeps_a_red_track_b_button(self) -> None:
        # fix-5 F2-65 INVERTS f9 §4.8: a d1 reject keeps the whole grid, so the
        # track-B button IS there — red, and its press pops the doctor's words.
        card = _mk_card(
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
        )
        assert _track_b_btn(card).style == "danger"

    def test_a_rejected_girl_on_a_running_donor_try_keeps_her_buttons(self) -> None:
        # The donor try LIFTS the stop (§4.4-4), so the full keyboard returns.
        card = _mk_card(
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
            events=_donor_try_events(),
        )
        assert _track_b_btn(card).style in ("primary", "success", "danger")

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

    def test_green_survives_on_a_lifted_stop(self) -> None:
        # f9 §4.8 replaced «rejected beats green»: with the stop lifted by the
        # donor try, an active stage paints green again.
        card = _mk_card(
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
            events=_donor_try_events(),
        )
        assert _track_b_btn(card).style == "success"
