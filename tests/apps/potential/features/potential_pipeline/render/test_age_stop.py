"""AGE_STOP surface (1d Task 16 / §D-4.13): every dispatch-shaped button pops
the explanation + renders red; ONLY Архив (+ return/back/edit) stays alive.
The Врач-2 red style now feeds from passport DOB via display_age."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    AGE_STOP_BLOCKED_ACTIONS,
    CardAction,
    PotCard,
)
from apps.potential.features.potential_pipeline.handlers.card import (
    _blocking_popup,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    build_sub_track_b_menu_keyboard,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import CardMode, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from libs.core.i18n import _lang_var
from libs.models.contact import Contact

_TODAY = date(2026, 7, 9)


@pytest.fixture
def uz() -> Iterator[None]:
    t = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(t)


def _card(
    *,
    mode: CardMode = CardMode.AGE_STOP,
    age: int | None = 42,
    date_of_birth: date | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Марьям",
            age=age,
            date_of_birth=date_of_birth,
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        analyses=AnalysesState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=mode,
    )


def test_popup_age_stop_for_track_actions_and_transfer() -> None:
    card = _card()
    for action in (
        CardAction.PERIOD_MENU,
        CardAction.ANALYSES_MENU,
        CardAction.OTHER,
        CardAction.DIF,
        CardAction.FLIGHT,
        CardAction.TRANSFER,
    ):
        popup = _blocking_popup(card, action)
        assert popup == MainCardTemplates.popup_age_stop(42), action


def test_age_stop_keyboard_red_actions_archive_alive() -> None:
    kb = build_main_card_keyboard(_card())
    styled: dict[str, str | None] = {}
    for row in kb.inline_keyboard:
        for btn in row:
            styled[btn.text] = getattr(btn, "style", None)
    # dispatch-shaped buttons are red; archive/back stay normal
    assert styled[MainCardTemplates.btn_other()] == "danger"
    assert styled[MainCardTemplates.btn_dif()] == "danger"
    assert styled[MainCardTemplates.btn_final()] == "danger"
    assert styled[MainCardTemplates.btn_transfer()] == "danger"
    assert styled[MainCardTemplates.btn_back_to_list()] != "danger"


def test_normal_mode_untouched() -> None:
    card = _card(mode=CardMode.NORMAL, age=24)
    assert _blocking_popup(card, CardAction.PERIOD_MENU) is None


def test_doctor2_style_uses_dob() -> None:
    # Probe basis: today reads contact.age only — anketa 30 + DOB→42 must
    # still go danger (display_age prefers the passport DOB).
    card = _card(mode=CardMode.NORMAL, age=30, date_of_birth=date(1984, 1, 1))
    kb = build_sub_track_b_menu_keyboard(card)
    styles = [getattr(b, "style", None) for row in kb.inline_keyboard for b in row]
    assert "danger" in styles


def test_popup_age_stop_uz_branch(uz: None) -> None:
    _ = uz
    text = MainCardTemplates.popup_age_stop(42)
    assert "42" in text and text != ""


def test_age_stop_keyboard_paint_matches_guard_set() -> None:
    kb = build_main_card_keyboard(_card())
    danger: set[CardAction] = set()
    normal: set[CardAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data is None:
                continue  # ✏️ WebApp button has no callback action
            action = PotCard.unpack(btn.callback_data).action
            target = danger if getattr(btn, "style", None) == "danger" else normal
            target.add(action)
    present = danger | normal
    assert danger == AGE_STOP_BLOCKED_ACTIONS & present
    assert normal & AGE_STOP_BLOCKED_ACTIONS == set()
    # the ONLY guarded actions without a button are the stale-keyboard pair
    assert AGE_STOP_BLOCKED_ACTIONS - present == {
        CardAction.PERIOD,
        CardAction.ANALYSES,
    }
