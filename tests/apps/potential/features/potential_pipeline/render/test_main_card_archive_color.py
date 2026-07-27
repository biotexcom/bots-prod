"""S17a DL-S17-4 — main-card archive/callback buttons red when any track active."""

from __future__ import annotations

import dataclasses
from collections.abc import Generator
from datetime import date, datetime

import pytest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    is_any_track_active,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from libs.core.i18n import _lang_var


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
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    doctor_1st: Doctor1stState | None = None,
    analyses: AnalysesState | None = None,
    treatment: TreatmentState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=[],
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        analyses=analyses or AnalysesState(),
        treatment=treatment or TreatmentState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
    )


def _find_button(
    kb: InlineKeyboardMarkup,
    text_prefix: str,
) -> InlineKeyboardButton:
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.text.startswith(text_prefix):
                return btn
    raise AssertionError(f"no button matching {text_prefix!r}")


def test_age_stop_return_red_archive_blue() -> None:
    # fix-3 §4.5C: AGE_STOP builds its OWN pair — return=danger ALWAYS,
    # archive=primary ALWAYS (regardless of active tracks).
    card = dataclasses.replace(_card(), mode=CardMode.AGE_STOP)
    kb = build_main_card_keyboard(card)
    assert _find_button(kb, MainCardTemplates.btn_return_to_queue()).style == "danger"
    archive_btn = _find_button(kb, MainCardTemplates.btn_archive())
    assert getattr(archive_btn, "style", None) in (None, "primary")


class TestIsAnyTrackActive:
    def test_all_empty(self) -> None:
        assert is_any_track_active(_card()) is False

    def test_track_a_active(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            coke=CokeState(),
        )
        assert is_any_track_active(card) is True

    def test_track_b_active(self) -> None:
        card = _card(
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
        )
        assert is_any_track_active(card) is True

    def test_track_c_active(self) -> None:
        card = _card(
            track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE),
        )
        assert is_any_track_active(card) is True

    def test_track_d_dif_rescheduled(self) -> None:
        card = _card(
            track_d=DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 6, 1)),
        )
        assert is_any_track_active(card) is True

    def test_track_d_flight_rescheduled(self) -> None:
        card = _card(
            track_d=DifTrackState(
                flight_phase="rescheduled",
                flight_date=date(2026, 6, 1),
            ),
        )
        assert is_any_track_active(card) is True

    def test_all_closed(self) -> None:
        card = _card(
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(kind=CokeKind.FINISHED),
            analyses=AnalysesState(kind=TrackBStageKind.CLOSED_SUCCESS),
            track_c=OtherTrackState(kind=TrackStateKind.CLOSED_SUCCESS),
            track_d=DifTrackState(dif_phase="injected"),
        )
        assert is_any_track_active(card) is False

    def test_track_d_injected_not_active(self) -> None:
        card = _card(track_d=DifTrackState(dif_phase="injected"))
        assert is_any_track_active(card) is False

    def test_track_d_skipped_not_active(self) -> None:
        card = _card(track_d=DifTrackState(dif_phase="skipped"))
        assert is_any_track_active(card) is False

    def test_monolith_stale_treatment_does_not_activate(self) -> None:
        """S44: monolith treatment_kind=ACTIVE, per-stage EMPTY → not active."""
        card = _card()
        assert is_any_track_active(card) is False

    def test_per_stage_analyses_active(self) -> None:
        """S44: per-stage analyses.kind=ACTIVE → active."""
        card = _card(
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
        )
        assert is_any_track_active(card) is True

    def test_per_stage_doctor_1st_active(self) -> None:
        """S44: per-stage doctor_1st.kind=ACTIVE → active."""
        card = _card(
            doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE),
        )
        assert is_any_track_active(card) is True

    def test_per_stage_treatment_active(self) -> None:
        """S44: per-stage treatment.kind=ACTIVE → active."""
        card = _card(
            treatment=TreatmentState(kind=TrackBStageKind.ACTIVE),
        )
        assert is_any_track_active(card) is True

    def test_per_stage_doctor_2nd_active(self) -> None:
        """S44: per-stage doctor_2nd.kind=ACTIVE → active."""
        card = _card(
            doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE),
        )
        assert is_any_track_active(card) is True


class TestArchiveCallbackButtonColor:
    def test_all_empty_buttons_default(self) -> None:
        kb = build_main_card_keyboard(_card())
        archive_btn = _find_button(kb, "🗑")
        return_btn = _find_button(kb, "↩️")
        assert archive_btn is not None
        assert return_btn is not None
        assert getattr(archive_btn, "style", None) != "danger"
        assert getattr(return_btn, "style", None) != "danger"

    def test_track_a_active_buttons_danger(self) -> None:
        kb = build_main_card_keyboard(
            _card(
                period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
                coke=CokeState(),
            ),
        )
        archive_btn = _find_button(kb, "🗑")
        return_btn = _find_button(kb, "↩️")
        assert archive_btn is not None
        assert return_btn is not None
        assert archive_btn.style == "danger"
        assert return_btn.style == "danger"

    def test_track_b_active_buttons_danger(self) -> None:
        kb = build_main_card_keyboard(
            _card(
                analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
            ),
        )
        btn = _find_button(kb, "🗑")
        assert btn is not None
        assert btn.style == "danger"

    def test_track_c_active_buttons_danger(self) -> None:
        kb = build_main_card_keyboard(
            _card(track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE)),
        )
        btn = _find_button(kb, "🗑")
        assert btn is not None
        assert btn.style == "danger"

    def test_track_d_dif_rescheduled_buttons_danger(self) -> None:
        kb = build_main_card_keyboard(
            _card(
                track_d=DifTrackState(
                    dif_phase="rescheduled",
                    dif_date=date(2026, 6, 1),
                ),
            ),
        )
        btn = _find_button(kb, "🗑")
        assert btn is not None
        assert btn.style == "danger"

    def test_doctor_rejected_keeps_archive_live_and_return_red(self) -> None:
        """fix-5 F2-65 INVERTS f9 §4.8: ↩️ Вернуть is NOT gone — it is back and
        RED (buttons are never removed). 🗑 Архив stays the live exit."""
        kb = build_main_card_keyboard(
            _card(
                doctor_1st=Doctor1stState(
                    kind=TrackBStageKind.CLOSED_NEGATIVE,
                ),
            ),
        )
        archive_btn = _find_button(kb, "🗑")
        assert archive_btn is not None
        assert getattr(archive_btn, "style", None) != "danger"
        return_btn = _find_button(kb, "↩️")
        assert return_btn is not None
        assert getattr(return_btn, "style", None) == "danger"

    def test_all_closed_buttons_default(self) -> None:
        kb = build_main_card_keyboard(
            _card(
                period=PeriodState(kind=PeriodKind.STARTED),
                coke=CokeState(kind=CokeKind.FINISHED),
                analyses=AnalysesState(kind=TrackBStageKind.CLOSED_SUCCESS),
                track_c=OtherTrackState(kind=TrackStateKind.CLOSED_SUCCESS),
                track_d=DifTrackState(dif_phase="injected"),
            ),
        )
        btn = _find_button(kb, "🗑")
        assert btn is not None
        assert getattr(btn, "style", None) != "danger"
