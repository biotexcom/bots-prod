"""S26: submenus only have action buttons + ◀ Назад."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from unittest.mock import MagicMock

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.render.sub_track_a_menu import (
    build_sub_track_a_menu_keyboard,
)
from potential.features.potential_pipeline.render.sub_track_b_menu import (
    build_sub_track_b_menu_keyboard,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


@pytest.fixture
def sample_card() -> PotentialCardData:
    contact = Contact(
        id=1,
        name="Тест",
        created_at=datetime(2026, 5, 1),
        updated_at=datetime(2026, 5, 1),
    )
    return PotentialCardData(
        contact=contact,
        phones=[MagicMock()],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        mode=CardMode.NORMAL,
    )


class TestTrackAMenuNoArchiveReturn:
    def test_no_archive_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_a_menu_keyboard(sample_card)
        all_cb = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        archive_cb = PotCard(action=CardAction.ARCHIVE).pack()
        assert archive_cb not in all_cb

    def test_no_return_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_a_menu_keyboard(sample_card)
        all_cb = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        return_cb = PotCard(action=CardAction.RETURN_TO_QUEUE).pack()
        assert return_cb not in all_cb

    def test_no_edit_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_a_menu_keyboard(sample_card)
        all_web_apps = [
            btn.web_app for row in kb.inline_keyboard for btn in row if btn.web_app
        ]
        assert not all_web_apps

    def test_has_back_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_a_menu_keyboard(sample_card)
        all_text = [btn.text for row in kb.inline_keyboard for btn in row]
        assert any("Назад" in t or "Orqaga" in t for t in all_text)

    def test_has_period_and_coke_buttons(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_a_menu_keyboard(sample_card)
        all_cb = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        assert any("period" in cb for cb in all_cb)
        assert any("coke" in cb for cb in all_cb)

    def test_exactly_two_rows(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_a_menu_keyboard(sample_card)
        assert len(kb.inline_keyboard) == 2


class TestTrackBMenuNoArchiveReturn:
    def test_no_archive_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_b_menu_keyboard(sample_card)
        all_cb = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        archive_cb = PotCard(action=CardAction.ARCHIVE).pack()
        assert archive_cb not in all_cb

    def test_no_return_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_b_menu_keyboard(sample_card)
        all_cb = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        return_cb = PotCard(action=CardAction.RETURN_TO_QUEUE).pack()
        assert return_cb not in all_cb

    def test_no_edit_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_b_menu_keyboard(sample_card)
        all_web_apps = [
            btn.web_app for row in kb.inline_keyboard for btn in row if btn.web_app
        ]
        assert not all_web_apps

    def test_has_back_button(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_b_menu_keyboard(sample_card)
        all_text = [btn.text for row in kb.inline_keyboard for btn in row]
        assert any("Назад" in t or "Orqaga" in t for t in all_text)

    def test_has_four_stage_buttons(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_b_menu_keyboard(sample_card)
        all_cb = [
            btn.callback_data
            for row in kb.inline_keyboard
            for btn in row
            if btn.callback_data
        ]
        assert any("analyses" in cb for cb in all_cb)
        assert any("doctor_1st" in cb for cb in all_cb)
        assert any("treatment" in cb for cb in all_cb)
        assert any("doctor_2nd" in cb for cb in all_cb)

    def test_exactly_three_rows(self, sample_card: PotentialCardData) -> None:
        kb = build_sub_track_b_menu_keyboard(sample_card)
        assert len(kb.inline_keyboard) == 3
