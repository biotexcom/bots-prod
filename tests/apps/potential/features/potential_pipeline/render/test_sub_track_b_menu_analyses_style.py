"""F2-43: [🧪 Анализы] in the medicine menu follows the main card's rule.

The lab's «не пришла» auto-close is a bare FACT — the manager still owes the
reason, so the stage stays GREEN until he closes it himself. Both button sites
read ONE predicate (`analyses_owes_reason`), so they cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest
from aiogram.types import InlineKeyboardMarkup

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    build_sub_track_b_menu_keyboard,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import ReasonCode, TrackBStageKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _card(analyses: AnalysesState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact.model_validate(
            {
                "id": 1,
                "name": "Тест",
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
        analyses=analyses,
    )


def _analyses_style(kb: InlineKeyboardMarkup) -> str | None:
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and "analyses" in btn.callback_data:
                return btn.style
    raise AssertionError("no [🧪 Анализы] button in the medicine menu")


def test_lab_no_show_keeps_the_analyses_stage_green() -> None:
    kb = build_sub_track_b_menu_keyboard(
        _card(
            AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_reason_code=ReasonCode.LAB_NO_SHOW.value,
                closed_at=date(2026, 7, 22),
            )
        )
    )
    assert _analyses_style(kb) == "success"


def test_manager_reasoned_close_turns_the_analyses_stage_blue() -> None:
    kb = build_sub_track_b_menu_keyboard(
        _card(
            AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                closed_reason_code=ReasonCode.NO_SHOW.value,
                closed_at=date(2026, 7, 22),
            )
        )
    )
    assert _analyses_style(kb) == "primary"
