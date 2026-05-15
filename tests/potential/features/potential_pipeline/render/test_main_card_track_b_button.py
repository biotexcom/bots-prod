"""Task 13.1 — dynamic Track B button label/icon per substage (Rule 10).

appointment     → 🧪 Анализы
doctor_1st_waiting → 🥼 1-й врач
treatment       → 🤒 Лечение
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisSubstage,
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(
    *,
    substage: AnalysisSubstage | None = None,
    kind: TrackStateKind = TrackStateKind.ANALYSIS_ACTIVE,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=kind, substage=substage),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _track_b_button_text(card: PotentialCardData) -> str:
    """Extract Track B button text from the keyboard."""
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and "analyses" in btn.callback_data:
                return btn.text
    raise AssertionError("Track B button not found in keyboard")


@pytest.mark.parametrize(
    ("substage", "kind", "expected_label"),
    [
        ("appointment", TrackStateKind.ANALYSIS_ACTIVE, "🧪 Анализы"),
        ("doctor_1st_waiting", TrackStateKind.ANALYSIS_ACTIVE, "🥼 1-й врач"),
        ("treatment", TrackStateKind.TREATMENT_ACTIVE, "🤒 Лечение"),
        ("donor_2nd_waiting", TrackStateKind.WAITING_DONOR_VERDICT, "🥼🥼 2-й врач"),
        (None, TrackStateKind.EMPTY, "🧪 Анализы"),
        ("doctor_1st", TrackStateKind.CLOSED_NEGATIVE, "🧪 Анализы"),
    ],
)
def test_track_b_button_label_per_substage(
    substage: AnalysisSubstage | None,
    kind: TrackStateKind,
    expected_label: str,
) -> None:
    card = _mk_card(substage=substage, kind=kind)
    assert _track_b_button_text(card) == expected_label


@pytest.fixture()
def _uz_lang() -> Generator[None]:
    token = _lang_var.set("uz")
    yield
    _lang_var.reset(token)


@pytest.mark.parametrize(
    ("substage", "kind", "expected_label"),
    [
        ("appointment", TrackStateKind.ANALYSIS_ACTIVE, "🧪 Tahlillar"),
        ("doctor_1st_waiting", TrackStateKind.ANALYSIS_ACTIVE, "🥼 1-shifor"),
        ("treatment", TrackStateKind.TREATMENT_ACTIVE, "🤒 Davolash"),
        ("donor_2nd_waiting", TrackStateKind.WAITING_DONOR_VERDICT, "🥼🥼 2-shifor"),
    ],
)
def test_track_b_button_label_uz(
    _uz_lang: None,
    substage: AnalysisSubstage | None,
    kind: TrackStateKind,
    expected_label: str,
) -> None:
    card = _mk_card(substage=substage, kind=kind)
    assert _track_b_button_text(card) == expected_label


class TestAnketaIncompleteStyle:
    def test_analyses_button_danger_when_anketa_incomplete(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Маша",
                created_at=datetime(2026, 4, 1),
                updated_at=datetime(2026, 4, 1),
                age=29,
                height=None,
                weight=None,
            ),
            phones=[],
            events=[],
            track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        analyses_btn = kb.inline_keyboard[0][1]
        assert analyses_btn.style == "danger"

    def test_analyses_button_not_danger_when_anketa_complete(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Маша",
                created_at=datetime(2026, 4, 1),
                updated_at=datetime(2026, 4, 1),
                age=29,
                height=158,
                weight=50,
                children_count=1,
                cesarean_count=0,
            ),
            phones=[],
            events=[],
            track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        analyses_btn = kb.inline_keyboard[0][1]
        assert analyses_btn.style != "danger"
