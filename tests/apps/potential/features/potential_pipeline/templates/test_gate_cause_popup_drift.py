"""GateCause ↔ popup exhaustiveness drift-lock (f8b design §4.7, row 15).

Every `GateCause` member must have a popup home: it is either the
`rejected_stop` full-stop cause or a key of `_DIF_CAUSE_POPUPS` /
`_FLIGHT_CAUSE_POPUPS` in `main_card.py`. A new cause without a popup would
surface as a silent dead button — this lock makes it a RED test instead.
Declared GREEN at birth (a lock pinning correct current state)."""

from __future__ import annotations

from typing import get_args

import pytest

from apps.potential.features.potential_pipeline.templates.main_card import (
    _DIF_CAUSE_POPUPS,
    _FLIGHT_CAUSE_POPUPS,
    popup_for_cause,
)
from apps.potential.services.program_age_block import GateCause


def test_every_gate_cause_member_has_a_popup_home() -> None:
    members = set(get_args(GateCause.__value__))
    # `rejected_stop` and `pre_entry_stop` are the two full-stop causes whose
    # popup `popup_for_cause` special-cases across BOTH gates (f9 §4.7).
    covered = (
        {"rejected_stop", "pre_entry_stop"}
        | set(_DIF_CAUSE_POPUPS)
        | set(_FLIGHT_CAUSE_POPUPS)
    )
    assert members == covered


@pytest.mark.parametrize(
    "cause", [*sorted(_DIF_CAUSE_POPUPS), "rejected_stop", "pre_entry_stop"]
)
def test_dif_causes_resolve(cause: GateCause) -> None:
    assert popup_for_cause(cause, gate="dif")


@pytest.mark.parametrize(
    "cause", [*sorted(_FLIGHT_CAUSE_POPUPS), "rejected_stop", "pre_entry_stop"]
)
def test_flight_causes_resolve(cause: GateCause) -> None:
    assert popup_for_cause(cause, gate="flight")
