"""F2-65 §1: a FULL-STOP card keeps every button — closed ones RED, three live.

Replaces the f9 §4.8 three-button collapse (owner ANNULLED it 2026-07-23:
«что за бред… я так изначально хотел [красные с тостом]»). The card always
looks normal; a closed action is a RED button whose press only pops a toast.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest
from aiogram.types import InlineKeyboardMarkup

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.callbacks import (
    STOP_BLOCKED_ACTIONS,
    CardAction,
    PotCard,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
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

# ✏️ Изменить is a WebApp button — it carries no callback_data, so it is live by
# construction and cannot appear in either style set.
_LIVE_IN_STOP = frozenset({CardAction.ARCHIVE, CardAction.BACK_TO_LIST})


@pytest.fixture
def stopped_card() -> PotentialCardData:
    """A girl whose doctor-1 verdict is a REJECT and no donor try is running —
    `compute_conduit_gates` reads that as `full_stop` (program_age_block §4.4-4)."""
    return PotentialCardData(
        contact=Contact.model_validate(
            {
                "id": 1,
                "name": "Тест",
                "program_type": "surrogate",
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
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            verdict="rejected",
            full_ru="Гидросальпинкс",
        ),
        doctor_2nd=Doctor2ndState(),
        age_block=compute_program_age_block(
            dob=None,
            anketa_age=30,
            effective_program="surrogate",
            donor_rejected=False,
            today=date(2026, 7, 27),
        ),
    )


def _actions_by_style(
    kb: InlineKeyboardMarkup,
) -> tuple[set[CardAction], set[CardAction]]:
    danger: set[CardAction] = set()
    normal: set[CardAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data is None:  # the ✏️ WebApp button
                continue
            action = PotCard.unpack(btn.callback_data).action
            (danger if btn.style == "danger" else normal).add(action)
    return danger, normal


def test_full_stop_card_keeps_the_whole_button_grid(
    stopped_card: PotentialCardData,
) -> None:
    kb = build_main_card_keyboard(stopped_card, webapp_url="https://x")
    danger, normal = _actions_by_style(kb)
    present = danger | normal
    # the collapse is gone: the dispatch-shaped buttons are all still THERE
    assert CardAction.PERIOD_MENU in present
    assert CardAction.ANALYSES_MENU in present
    assert CardAction.DIF in present
    assert CardAction.FLIGHT in present
    assert CardAction.OTHER in present


def test_full_stop_paints_every_blocked_action_red(
    stopped_card: PotentialCardData,
) -> None:
    kb = build_main_card_keyboard(stopped_card, webapp_url="https://x")
    danger, normal = _actions_by_style(kb)
    present = danger | normal
    # norm 5: paint derives from the guard set — they can never disagree.
    assert danger == STOP_BLOCKED_ACTIONS & present
    assert normal & STOP_BLOCKED_ACTIONS == set()


def test_full_stop_keeps_archive_and_back_live(
    stopped_card: PotentialCardData,
) -> None:
    kb = build_main_card_keyboard(stopped_card, webapp_url="https://x")
    _, normal = _actions_by_style(kb)
    assert normal >= _LIVE_IN_STOP
