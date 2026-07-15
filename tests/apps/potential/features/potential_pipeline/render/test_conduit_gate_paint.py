"""ф6 T5 — ДИФ/Вылет keyboard paint + flight-gate driven by ConduitGates."""

from __future__ import annotations

from datetime import date, datetime

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.handlers.card import flight_gate_cause
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.program_age_block import compute_program_age_block

_ACT = TrackBStageKind.ACTIVE
_CS = TrackBStageKind.CLOSED_SUCCESS


def _card(
    *,
    program_type: str = "surrogate",
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
) -> PotentialCardData:
    block = compute_program_age_block(
        dob=None,
        anketa_age=30,
        effective_program=program_type,
        donor_rejected=False,
        today=date(2026, 7, 15),
    )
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
        track_d=DifTrackState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        age_block=block,
    )


def _btn(kb: InlineKeyboardMarkup, text: str) -> InlineKeyboardButton:
    for row in kb.inline_keyboard:
        for b in row:
            if b.text.startswith(text):
                return b
    raise AssertionError(f"no button {text!r}")


def test_verdict_pending_paints_dif_and_flight_danger() -> None:
    card = _card(doctor_1st=Doctor1stState(kind=_ACT, awaiting_conclusion=True))
    kb = build_main_card_keyboard(card)
    assert _btn(kb, MainCardTemplates.btn_dif()).style == "danger"
    assert _btn(kb, MainCardTemplates.btn_final()).style == "danger"


def test_cure_first_paints_dif_and_flight_danger() -> None:
    card = _card(doctor_1st=Doctor1stState(kind=_CS, verdict="cure_first"))
    kb = build_main_card_keyboard(card)
    assert _btn(kb, MainCardTemplates.btn_dif()).style == "danger"
    assert _btn(kb, MainCardTemplates.btn_final()).style == "danger"


def test_approved_opens_dif_and_flight() -> None:
    card = _card(doctor_1st=Doctor1stState(kind=_CS, verdict="approved"))
    kb = build_main_card_keyboard(card)
    assert _btn(kb, MainCardTemplates.btn_dif()).style != "danger"
    assert _btn(kb, MainCardTemplates.btn_final()).style != "danger"


def test_flight_gate_cause_pending_girl() -> None:
    card = _card(doctor_1st=Doctor1stState(kind=_ACT, awaiting_conclusion=True))
    assert flight_gate_cause(card) == "verdict_pending"


def test_flight_gate_cause_none_when_approved() -> None:
    card = _card(doctor_1st=Doctor1stState(kind=_CS, verdict="approved"))
    assert flight_gate_cause(card) is None
