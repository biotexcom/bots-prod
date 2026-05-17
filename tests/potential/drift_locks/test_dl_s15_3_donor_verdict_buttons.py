"""DL-S15-3 — donor verdict buttons render iff state.kind == WAITING_DONOR_VERDICT.

Pure-render assertions on `build_sub_donor_verdict_keyboard` (positive
case) and `build_main_card_keyboard` (negative — main card never emits
DONOR_OK / DONOR_REJECTED for any Track B state).
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.models.enums import ContactStatus
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    build_sub_donor_verdict_keyboard,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    CokeState,
    PeriodState,
    CokeState,
    PeriodState,
    PeriodTrackState,
)

_DONOR_ACTIONS = {TrackBSubAction.DONOR_OK, TrackBSubAction.DONOR_REJECTED}


@pytest.fixture(autouse=True)
def _ru() -> None:
    _lang_var.set("ru")


def _card(track_b: AnalysisTrackState) -> PotentialCardData:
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
        period=PeriodState(), coke=CokeState(),
        track_b=track_b,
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
    "track_b",
    [
        AnalysisTrackState(kind=TrackStateKind.EMPTY),
        AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 5, 10),
        ),
        AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="doctor_1st_waiting",
            submitted_at=date(2026, 5, 15),
        ),
        AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=date(2026, 6, 14),
        ),
        AnalysisTrackState(
            kind=TrackStateKind.WAITING_DONOR_VERDICT,
            substage="donor_2nd_waiting",
            donor_verdict_at=date(2026, 5, 22),
        ),
        AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            substage="doctor_1st",
            closed_at=date(2026, 5, 18),
            verdict="ok",
        ),
        AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            substage="doctor_2nd",
            closed_at=date(2026, 5, 22),
            verdict="ok",
        ),
        AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            substage="doctor_2nd",
            closed_at=date(2026, 5, 22),
            verdict="rejected",
        ),
        AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="doctor_1st",
            closed_at=date(2026, 5, 18),
            verdict="rejected",
        ),
    ],
)
def test_main_card_keyboard_never_renders_donor_buttons(
    track_b: AnalysisTrackState,
) -> None:
    kb = build_main_card_keyboard(_card(track_b))
    assert not _has_donor_action(kb)
