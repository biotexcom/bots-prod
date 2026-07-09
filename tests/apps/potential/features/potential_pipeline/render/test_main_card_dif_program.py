"""💉 ДИФ button colored red BY PROGRAM (fix-3 §4.5D)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime
from typing import Literal

import pytest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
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


def _find_button(kb: InlineKeyboardMarkup, text_prefix: str) -> InlineKeyboardButton:
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.text.startswith(text_prefix):
                return btn
    raise AssertionError(f"no button matching {text_prefix!r}")


def test_dif_red_for_donor_program() -> None:
    card = _card(age_block=_blk(effective_program="donor"), program_type="donor")
    kb = build_main_card_keyboard(card)
    assert _find_button(kb, MainCardTemplates.btn_dif()).style == "danger"


def test_active_dif_keeps_success() -> None:
    card = _card(
        age_block=_blk(effective_program="donor"),
        program_type="donor",
        dif_phase="rescheduled",
    )
    kb = build_main_card_keyboard(card)
    assert _find_button(kb, MainCardTemplates.btn_dif()).style == "success"
