"""dif_program_popup — the DIF dispatch guard by program (fix-3 §4.5D)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.handlers.card import (
    dif_program_popup,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.program_age_block import compute_program_age_block
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _blk(**over):
    args = {
        "dob": None,
        "anketa_age": None,
        "effective_program": None,
        "donor_rejected": False,
        "today": date(2026, 7, 8),
    }
    args.update(over)
    return compute_program_age_block(**args)


def _card(
    *,
    age_block=None,
    dif_phase: str | None = None,
    program_type: str | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact.model_validate(
            {
                "id": 1,
                "name": "Тест",
                "program_type": program_type,
                "created_at": datetime(2026, 5, 1),
                "updated_at": datetime(2026, 5, 1),
            }
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(),
        track_d=DifTrackState(dif_phase=dif_phase),
        age_block=age_block,
    )


def test_donor_program_pops() -> None:
    card = _card(age_block=_blk(effective_program="donor"), program_type="donor")
    assert "Донорам ДИФ не колют" in dif_program_popup(card)


def test_surrogate_donor_pops_kyiv() -> None:
    card = _card(
        age_block=_blk(effective_program="surrogate_donor"),
        program_type="surrogate_donor",
    )
    assert "Киеве" in dif_program_popup(card)


def test_active_dif_stays_reachable() -> None:
    card = _card(
        age_block=_blk(effective_program="donor"),
        program_type="donor",
        dif_phase="rescheduled",
    )
    assert dif_program_popup(card) is None


def test_no_block_no_popup() -> None:
    assert dif_program_popup(_card()) is None
