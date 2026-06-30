"""DL-S15-3 — donor verdict buttons render iff state.kind == WAITING_DONOR_VERDICT.

Pure-render assertions on `build_sub_donor_verdict_keyboard` (positive
case) and `build_main_card_keyboard` (negative — main card never emits
DONOR_OK / DONOR_REJECTED for any Track B state).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from apps.call_bot.models.contact import Contact
from apps.call_bot.models.enums import ContactStatus
from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from apps.potential.features.potential_pipeline.render.sub_donor_verdict import (
    build_sub_donor_verdict_keyboard,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from libs.core.i18n import _lang_var

_DONOR_ACTIONS = {TrackBSubAction.DONOR_OK, TrackBSubAction.DONOR_REJECTED}


@pytest.fixture(autouse=True)
def _ru() -> None:
    _lang_var.set("ru")


def _card(
    *,
    analyses: AnalysesState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    treatment: TreatmentState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            status=ContactStatus.HOT,
            program_type="surrogate_donor",
            created_at=datetime(2026, 5, 1, tzinfo=UTC),
            updated_at=datetime(2026, 5, 1, tzinfo=UTC),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _has_donor_action(kb: object) -> bool:
    for row in kb.inline_keyboard:  # type: ignore[attr-defined]
        for btn in row:
            if not btn.callback_data:
                continue
            try:
                cb = TrackBSub.unpack(btn.callback_data)
            except (ValueError, KeyError, TypeError):
                continue
            if cb.action in _DONOR_ACTIONS:
                return True
    return False


# -- positive case: WAITING_DONOR_VERDICT renders the buttons --------------


def test_sub_donor_verdict_keyboard_renders_donor_buttons() -> None:
    kb = build_sub_donor_verdict_keyboard(contact_id=1)
    assert _has_donor_action(kb)


# -- negative cases: main card NEVER shows donor buttons -------------------


@pytest.mark.parametrize(
    "card",
    [
        _card(),
        _card(
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 5, 10)
            )
        ),
        _card(
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE, submitted_at=date(2026, 5, 15)
            )
        ),
        _card(
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 14)
            )
        ),
        _card(
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 22)
            )
        ),
        _card(
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.CLOSED_SUCCESS,
                closed_at=date(2026, 5, 18),
                verdict="ok",
            )
        ),
        _card(
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.CLOSED_SUCCESS,
                closed_at=date(2026, 5, 22),
                verdict="ok",
            )
        ),
        _card(
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 5, 22),
                verdict="rejected",
            )
        ),
        _card(
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_at=date(2026, 5, 18),
                verdict="rejected",
            )
        ),
    ],
)
def test_main_card_keyboard_never_renders_donor_buttons(
    card: PotentialCardData,
) -> None:
    kb = build_main_card_keyboard(card)
    assert not _has_donor_action(kb)
