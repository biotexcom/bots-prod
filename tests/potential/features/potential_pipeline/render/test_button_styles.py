"""Three-color button system: blue (primary), green (success), red (danger)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime
from unittest.mock import MagicMock

import pytest

from call_bot.models.contact import Contact
from call_bot.models.enums import City
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.card_data import PotentialCardData
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.treatment_state import TreatmentState
from potential.models.finale import FinalePreconditions
from potential.models.period_enums import CokeKind, PeriodKind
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


def _contact() -> Contact:
    return Contact(
        id=1,
        name="Тест",
        city=City.TASHKENT,
        created_at=datetime(2026, 5, 1),
        updated_at=datetime(2026, 5, 1),
        age=29,
        height=158,
        weight=50,
        children_count=1,
        cesarean_count=0,
    )


def _style_for_action(card: PotentialCardData, action_substr: str) -> str | None:
    kb = build_main_card_keyboard(card)
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and action_substr in btn.callback_data:
                return getattr(btn, "style", None)
    return None


def _extract_track_buttons(card: PotentialCardData) -> dict[str, str | None]:
    kb = build_main_card_keyboard(card)
    result: dict[str, str | None] = {}
    for row in kb.inline_keyboard[:2]:
        for btn in row:
            if btn.callback_data:
                result[btn.callback_data] = getattr(btn, "style", None)
    return result


class TestGreenActiveButtons:
    def test_period_waiting_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 15)),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "period") == "success"

    def test_coke_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=5
            ),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "period") == "success"

    def test_analysis_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.ANALYSIS_ACTIVE,
                appointment_date=date(2026, 5, 20),
                substage="appointment",
                analyses_kind=TrackBStageKind.ACTIVE,
            ),
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "analyses") == "success"

    def test_treatment_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                substage="treatment",
                treatment_end_date=date(2026, 6, 1),
                treatment_kind=TrackBStageKind.ACTIVE,
            ),
            treatment=TreatmentState(kind=TrackBStageKind.ACTIVE),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "analyses") == "success"

    def test_other_active_green(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 30),
            ),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "other") == "success"

    def test_dif_rescheduled_green(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Тест",
                program_type="surrogate",
                created_at=datetime(2026, 5, 1),
                updated_at=datetime(2026, 5, 1),
            ),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=date(2026, 6, 10),
            ),
            final=None,
            mode=CardMode.NORMAL,
            finale_preconditions=FinalePreconditions(
                met=True,
                previous_coke_event_id=1,
                previous_analysis_event_id=2,
            ),
        )
        assert _style_for_action(card, "dif") == "success"


class TestBlueDefaultButtons:
    def test_empty_tracks_with_coke_active_are_primary(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=10
            ),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "analyses")
        assert style is None or style == "primary"

    def test_analyses_primary_when_no_coke_s23a(self) -> None:
        """S23a §3: no coke gate — analyses is primary (blue) when empty."""
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "analyses")
        assert style is None or style == "primary"


class TestRedBlockedButtons:
    def test_doctor_rejected_all_track_buttons_danger(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                substage="doctor_1st",
                closed_at=date(2026, 4, 25),
            ),
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        styles = _extract_track_buttons(card)
        for cb, style in styles.items():
            assert style == "danger", f"Button {cb} not danger: {style}"

    def test_other_active_blocks_period_and_analyses_red(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=date(2026, 5, 30),
            ),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "period") == "danger"
        assert _style_for_action(card, "analyses") == "danger"

    def test_track_a_active_blocks_other_red(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 15)),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "other") == "danger"


class TestNoCokGateButtonStyle:
    """S23a §3: coke gate removed — analyses always accessible."""

    def test_coke_day_5_analyses_primary(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=5
            ),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "analyses")
        assert style is None or style == "primary"

    def test_no_coke_analyses_primary(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "analyses")
        assert style is None or style == "primary"


class TestTrackDBlocksOther:
    """Kill mutant: remove is_track_d_active from _compute_track_c_style."""

    def test_track_d_active_blocks_other_red(self) -> None:
        card = PotentialCardData(
            contact=Contact(
                id=1,
                name="Тест",
                program_type="surrogate",
                created_at=datetime(2026, 5, 1),
                updated_at=datetime(2026, 5, 1),
            ),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            track_d=DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 6, 1)),
            final=None,
            mode=CardMode.NORMAL,
            finale_preconditions=FinalePreconditions(
                met=True,
                previous_coke_event_id=1,
                previous_analysis_event_id=2,
            ),
        )
        assert _style_for_action(card, "other") == "danger"


class TestWaitingCokeDoesNotBlockOther:
    """S29 Bug #12: WAITING_COKE is not an active action, doesn't block Другое."""

    def test_waiting_coke_other_button_primary(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=CardMode.NORMAL,
        )
        assert _style_for_action(card, "other") == "primary"


class TestDifFlightButtonStyleS23a:
    """S23a §3: no preconditions for DIF/Flight button style."""

    def test_dif_primary_when_not_active(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            track_d=DifTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        style = _style_for_action(card, "dif")
        assert style is None or style == "primary"


class TestTrackDLabel:
    """S23a §2 — DIF and Flight are always separate buttons."""

    def test_dif_and_flight_always_present(self) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            track_d=DifTrackState(),
            final=None,
            mode=CardMode.NORMAL,
        )
        kb = build_main_card_keyboard(card)
        btn_texts = [b.text for r in kb.inline_keyboard for b in r]
        assert "💉 ДИФ" in btn_texts
        assert "✈️ Вылет" in btn_texts


class TestEditButtonAllModes:
    """§14 — ✏️ Изменить visible on ALL card modes."""

    @pytest.mark.parametrize("mode", list(CardMode))
    def test_edit_button_present(self, mode: CardMode) -> None:
        card = PotentialCardData(
            contact=_contact(),
            phones=[MagicMock()],
            events=[],
            period=PeriodState(),
            coke=CokeState(),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            mode=mode,
        )
        kb = build_main_card_keyboard(card, webapp_url="https://example.com/webapp")
        btn_texts = [b.text for r in kb.inline_keyboard for b in r]
        assert any("Изменить" in t for t in btn_texts), (
            f"Edit button missing in mode {mode.value}: {btn_texts}"
        )
