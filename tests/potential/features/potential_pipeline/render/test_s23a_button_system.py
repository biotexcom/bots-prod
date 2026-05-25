from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest
from aiogram.types import InlineKeyboardMarkup

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    _action_btn_style,
    _compute_other_style,
    build_main_card_keyboard,
    count_active_actions,
)
from potential.models.analyses_state import AnalysesState
from potential.models.card_data import PotentialCardData
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": "Тест",
            "created_at": datetime(2026, 5, 1),
            "updated_at": datetime(2026, 5, 1),
        }
    )


def _card(
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    doctor_1st: Doctor1stState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    mode: CardMode = CardMode.NORMAL,
) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=[],
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        analyses=analyses or AnalysesState(),
        treatment=treatment or TreatmentState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        mode=mode,
    )


class TestCountActiveActions:
    def test_all_empty_returns_zero(self) -> None:
        assert count_active_actions(_card()) == 0

    def test_track_a_waiting_period_counts(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
        )
        assert count_active_actions(card) == 1

    def test_track_a_coke_active_counts(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=5
            ),
        )
        assert count_active_actions(card) == 1

    def test_track_b_analysis_active_counts(self) -> None:
        card = _card(
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
        )
        assert count_active_actions(card) == 1

    def test_dif_rescheduled_counts(self) -> None:
        card = _card(
            track_d=DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 6, 1))
        )
        assert count_active_actions(card) == 1

    def test_flight_rescheduled_counts(self) -> None:
        card = _card(
            track_d=DifTrackState(
                flight_phase="rescheduled", flight_date=date(2026, 6, 1)
            )
        )
        assert count_active_actions(card) == 1

    def test_dif_and_flight_count_separately(self) -> None:
        card = _card(
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=date(2026, 6, 1),
                flight_phase="rescheduled",
                flight_date=date(2026, 6, 5),
            )
        )
        assert count_active_actions(card) == 2

    def test_all_four_active(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=date(2026, 6, 1),
                flight_phase="rescheduled",
                flight_date=date(2026, 6, 5),
            ),
        )
        assert count_active_actions(card) == 4

    def test_closed_tracks_not_counted(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(kind=CokeKind.FINISHED),
            track_b=AnalysisTrackState(kind=TrackStateKind.CLOSED_NEGATIVE),
            track_d=DifTrackState(dif_phase="injected"),
        )
        assert count_active_actions(card) == 0

    def test_other_active_not_counted(self) -> None:
        card = _card(track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE))
        assert count_active_actions(card) == 0


class TestActionBtnStyle:
    def test_zero_active_all_primary(self) -> None:
        card = _card()
        assert _action_btn_style(card, is_active=False) == "primary"

    def test_active_button_is_success(self) -> None:
        card = _card()
        assert _action_btn_style(card, is_active=True) == "success"

    def test_two_active_inactive_is_primary(self) -> None:
        """S36: max-2 active limit removed — inactive button stays primary."""
        card = _card()
        assert _action_btn_style(card, is_active=False) == "primary"

    def test_two_active_active_is_success(self) -> None:
        card = _card()
        assert _action_btn_style(card, is_active=True) == "success"

    def test_other_active_all_danger(self) -> None:
        card = _card(track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE))
        assert _action_btn_style(card, is_active=False) == "danger"

    def test_doctor_rejected_all_danger(self) -> None:
        card = _card(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                substage="doctor_1st",
            ),
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
        )
        assert _action_btn_style(card, is_active=False) == "danger"


class TestComputeOtherStyle:
    def test_zero_active_is_primary(self) -> None:
        assert _compute_other_style(_card(), 0) == "primary"

    def test_any_active_is_danger(self) -> None:
        assert _compute_other_style(_card(), 1) == "danger"

    def test_other_active_is_success(self) -> None:
        card = _card(track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE))
        assert _compute_other_style(card, 0) == "success"

    def test_doctor_rejected_is_danger(self) -> None:
        card = _card(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_NEGATIVE,
                substage="doctor_1st",
            ),
            doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_NEGATIVE),
        )
        assert _compute_other_style(card, 0) == "danger"


def _find_button(kb: InlineKeyboardMarkup, text_prefix: str) -> object | None:
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.text.startswith(text_prefix):
                return btn
    return None


def _all_button_texts(kb: InlineKeyboardMarkup) -> list[str]:
    return [btn.text for row in kb.inline_keyboard for btn in row]


def _row_count(kb: InlineKeyboardMarkup) -> int:
    return len(kb.inline_keyboard)


class TestKeyboardLayout:
    def test_normal_mode_has_5_rows(self) -> None:
        kb = build_main_card_keyboard(_card())
        assert _row_count(kb) == 5

    def test_normal_mode_has_dif_button(self) -> None:
        kb = build_main_card_keyboard(_card())
        assert _find_button(kb, "💉") is not None

    def test_normal_mode_has_flight_button(self) -> None:
        kb = build_main_card_keyboard(_card())
        assert _find_button(kb, "✈️") is not None

    def test_dif_and_flight_are_separate_buttons(self) -> None:
        kb = build_main_card_keyboard(_card())
        dif = _find_button(kb, "💉")
        flight = _find_button(kb, "✈️")
        assert dif is not None and flight is not None
        assert dif.callback_data != flight.callback_data  # type: ignore[attr-defined]

    def test_edit_button_always_present_with_webapp_url(self) -> None:
        kb = build_main_card_keyboard(_card(), webapp_url="https://test.com")
        assert _find_button(kb, "✏️") is not None

    def test_back_and_transfer_on_last_row(self) -> None:
        kb = build_main_card_keyboard(_card())
        last_row = kb.inline_keyboard[-1]
        assert len(last_row) == 2
        assert last_row[0].text.startswith("◀")
        assert "🔄" in last_row[1].text


class TestKeyboardModeVisibility:
    def test_normal_shows_all_buttons(self) -> None:
        card = _card(mode=CardMode.NORMAL)
        kb = build_main_card_keyboard(card, webapp_url="https://test.com")
        texts = _all_button_texts(kb)
        assert any("↩️" in t for t in texts)
        assert any("🗑" in t for t in texts)
        assert any("✏️" in t for t in texts)
        assert any("◀" in t for t in texts)
        assert any("🌙" in t for t in texts)
        assert any("🧪" in t for t in texts)

    def test_in_program_shows_2_buttons(self) -> None:
        card = _card(mode=CardMode.IN_PROGRAM)
        kb = build_main_card_keyboard(card, webapp_url="https://test.com")
        texts = _all_button_texts(kb)
        assert any("✏️" in t for t in texts)
        assert any("◀" in t for t in texts)
        assert not any("↩️" in t for t in texts)
        assert not any("🗑" in t for t in texts)


class TestKeyboardButtonStyles:
    def test_one_active_green(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
        )
        kb = build_main_card_keyboard(card)
        period = _find_button(kb, "🌙")
        assert period is not None
        assert period.style == "success"  # type: ignore[attr-defined]

    def test_two_active_rest_primary(self) -> None:
        """S36: max-2 active limit removed — inactive buttons stay primary."""
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
        )
        kb = build_main_card_keyboard(card)
        dif = _find_button(kb, "💉")
        flight = _find_button(kb, "✈️")
        assert dif is not None and dif.style == "primary"  # type: ignore[attr-defined]
        assert flight is not None and flight.style == "primary"  # type: ignore[attr-defined]

    def test_other_active_all_actions_red(self) -> None:
        card = _card(track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE))
        kb = build_main_card_keyboard(card)
        period = _find_button(kb, "🌙")
        dif = _find_button(kb, "💉")
        assert period is not None and period.style == "danger"  # type: ignore[attr-defined]
        assert dif is not None and dif.style == "danger"  # type: ignore[attr-defined]
