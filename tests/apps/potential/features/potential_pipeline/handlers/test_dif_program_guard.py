"""dif_program_popup — the DIF dispatch guard by program (fix-3 §4.5D)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime
from typing import Literal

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
from apps.potential.services.program_age_block import (
    ProgramAgeBlock,
    compute_program_age_block,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _blk(
    *,
    dob: date | None = None,
    anketa_age: int | None = None,
    effective_program: str | None = None,
    donor_rejected: bool = False,
    today: date | None = date(2026, 7, 8),
) -> ProgramAgeBlock:
    return compute_program_age_block(
        dob=dob,
        anketa_age=anketa_age,
        effective_program=effective_program,
        donor_rejected=donor_rejected,
        today=today,
    )


def _card(
    *,
    age_block: ProgramAgeBlock | None = None,
    dif_phase: Literal["rescheduled", "injected", "skipped"] | None = None,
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
    popup = dif_program_popup(card)
    assert popup is not None
    assert "Донорам ДИФ не колется" in popup  # fix-4 §4.10 owner wording


def test_surrogate_donor_pops_clinic() -> None:
    # ф6 §4.16-D: the fix-4 «Киеве» wording is REPLACED by the owner verbatim.
    card = _card(
        age_block=_blk(effective_program="surrogate_donor"),
        program_type="surrogate_donor",
    )
    popup = dif_program_popup(card)
    assert popup is not None
    assert "ДИФ не назначаем" in popup and "позже в клинике" in popup


def test_active_dif_stays_reachable() -> None:
    card = _card(
        age_block=_blk(effective_program="donor"),
        program_type="donor",
        dif_phase="rescheduled",
    )
    assert dif_program_popup(card) is None


def test_no_block_no_popup() -> None:
    assert dif_program_popup(_card()) is None
